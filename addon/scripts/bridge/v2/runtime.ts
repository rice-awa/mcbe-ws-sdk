import type {
  CapabilityContext,
  CapabilityRegistry,
  V2CallOptions,
  V2CapabilityClient,
  V2RequestOptions,
} from "../capabilityRegistry";
import { utf8ByteLength } from "../chunking";
import { MAX_ERROR_MESSAGE_BYTES } from "../constants";
import { isObject, Message, V2ProtocolError } from "./codec";
import { CarrierCommandError, fragment, ReassemblyPool } from "./transport";
import { MANIFEST } from "./assets";
import { IncomingStream, registerStreamHandler, StreamHandler, StreamLimits, StreamManager } from "./streams";

type Timeout = (callback: () => void, milliseconds?: number) => () => void;
type Pending = { resolve: (value: Message) => void; reject: (reason: unknown) => void };

/** A matched MCBEWS/2 failure reply. Error.message remains "code: detail". */
export class RemoteCallError extends Error {
  constructor(
    readonly requestId: string,
    readonly code: string,
    readonly remoteMessage: string,
    readonly data?: unknown
  ) {
    super(`${code}: ${remoteMessage}`);
  }
}

/** The local send-and-reply deadline expired; the peer may have executed the call. */
export class RequestTimeoutError extends Error {
  constructor(readonly requestId: string) {
    super("request timed out");
  }
}

/** The endpoint closed or the caller cancelled before a reply settled the request. */
export class RequestClosedError extends Error {
  constructor(
    readonly reason: "closed" | "cancelled",
    readonly requestId?: string
  ) {
    super(reason === "closed" ? "endpoint closed" : "request cancelled");
  }
}

const FAILURE_CODES: Record<string, { code: string; fallback: string }> = {
  UNSUPPORTED_CAPABILITY: { code: "UNSUPPORTED_METHOD", fallback: "unsupported capability" },
  INVALID_REQUEST: { code: "INVALID_PARAMS", fallback: "invalid parameters" },
  CAPABILITY_FAILED: { code: "HANDLER_FAILED", fallback: "capability failed" },
};

/**
 * Keep a handler-supplied detail within the wire limit without splitting a
 * Unicode scalar value or leaking a lone surrogate.
 */
function boundedErrorDetail(value: unknown, fallback: string): string {
  if (typeof value !== "string" || !value) return fallback;
  let detail = "";
  let bytes = 0;
  for (const symbol of value) {
    const codePoint = symbol.codePointAt(0)!;
    const safe = codePoint >= 0xd800 && codePoint <= 0xdfff ? "\uFFFD" : symbol;
    const size = utf8ByteLength(safe);
    if (bytes + size > MAX_ERROR_MESSAGE_BYTES) break;
    detail += safe;
    bytes += size;
  }
  return detail || fallback;
}

export type V2EndpointOptions = {
  epoch: string;
  registry: CapabilityRegistry;
  send: (frame: string) => Promise<void>;
  timeout: Timeout;
  pool?: ReassemblyPool;
  maxPending?: number;
  maxActive?: number;
  features?: readonly string[];
  onClose?: () => void;
  streamLimits?: Partial<StreamLimits>;
  streamHandlers?: Map<string, StreamHandler>;
  dispatch?: (method: string, params: Message, context: CapabilityContext) => Promise<Message>;
};

/** A bounded endpoint whose reader pairs replies before dispatching capabilities. */
export class V2Endpoint implements V2CapabilityClient {
  readonly epoch: string;
  readonly features: ReadonlySet<string>;
  private readonly pool: ReassemblyPool;
  private readonly pending = new Map<string, Pending>();
  private readonly methods = new Set<string>();
  private readonly tasks = new Set<Promise<void>>();
  private readonly streams: StreamManager;
  private readonly streamHandlers: Map<string, StreamHandler>;
  private sequence = 0;
  private sending = 0;
  private closed = false;

  constructor(private readonly options: V2EndpointOptions) {
    if (!/^[A-Za-z0-9_-]{1,24}$/.test(options.epoch)) throw new Error("invalid epoch");
    this.epoch = options.epoch;
    this.features = new Set(
      (options.features ?? MANIFEST.negotiation.features).filter((feature) =>
        MANIFEST.negotiation.features.includes(feature)
      )
    );
    this.pool = options.pool ?? new ReassemblyPool();
    this.streamHandlers = options.streamHandlers ?? new Map();
    this.streams = new StreamManager({
      epoch: this.epoch,
      handlers: this.streamHandlers,
      nextId: () => this.nextId(),
      send: (message, cancelled) => this.send(message, cancelled),
      timeout: options.timeout,
      limits: options.streamLimits,
      context: (message, source, cancellation) => ({ ...this.context(message, source), cancellation }),
    });
  }

  private nextId(): string {
    if (this.closed) throw new Error("endpoint closed");
    this.sequence += 1;
    if (this.sequence > 9999999999) throw new Error("epoch exhausted");
    return `a.${this.epoch}.${this.sequence}`;
  }

  private checkFeatures(options: V2CallOptions, feature: string): void {
    const required = new Set(options.require ?? []);
    required.add(feature);
    if (options.metadata !== undefined || options.traceId !== undefined) required.add("metadata/1");
    const missing = [...required].filter((item) => !this.features.has(item));
    if (missing.length) throw new Error(`unsupported required features: ${missing.sort().join(", ")}`);
  }

  private metadata(options: V2CallOptions): Message {
    const meta = { ...options.metadata };
    if (Object.keys(meta).some((key) => key.startsWith("sdk."))) throw new Error("sdk.* metadata is reserved");
    if (options.traceId) meta["sdk.trace_id"] = options.traceId;
    return meta;
  }

  private async send(message: Message, cancelled: () => boolean = () => false): Promise<void> {
    if (this.sending >= (this.options.maxActive ?? 64)) throw new Error("send limit exceeded");
    this.sending += 1;
    try {
      for (const frame of fragment(message, this.nextId(), "up")) {
        if (this.closed || cancelled()) throw new Error("endpoint closed or request cancelled");
        await this.options.send(frame);
      }
    } finally {
      this.sending -= 1;
    }
  }

  /** Use one deadline for sending every fragment and waiting for the peer's reply. */
  async request(method: string, params: unknown, options: V2RequestOptions = {}): Promise<Message> {
    this.checkFeatures(options, "reverse/1");
    if (options.cancellation?.cancelled) throw new RequestClosedError("cancelled");
    if (this.closed) throw new RequestClosedError("closed");
    if (this.pending.size >= (this.options.maxPending ?? 128)) throw new Error("pending limit exceeded");
    const id = this.nextId();
    let entry!: Pending;
    let active = true;
    let cancelTimeout = () => {};
    let unsubscribe = () => {};
    const response = new Promise<Message>((resolve, reject) => {
      const finish = (complete: () => void) => {
        if (!active) return;
        active = false;
        this.pending.delete(id);
        cancelTimeout();
        unsubscribe();
        complete();
      };
      entry = {
        resolve: (value) => finish(() => resolve(value)),
        reject: (reason) => finish(() => reject(reason)),
      };
    });
    this.pending.set(id, entry);
    try {
      unsubscribe =
        options.cancellation?.onCancel(() => entry.reject(new RequestClosedError("cancelled", id))) ?? unsubscribe;
      if (!active) unsubscribe();
      if (active) {
        cancelTimeout = this.options.timeout(() => entry.reject(new RequestTimeoutError(id)));
        if (!active) cancelTimeout();
      }
      if (active) {
        void this.send(
          { v: MANIFEST.protocol, kind: "request", id, method, params, meta: this.metadata(options) },
          () => !active
        ).catch((error: unknown) => entry.reject(error));
      }
    } catch (error) {
      entry.reject(error);
    }
    const result = await response;
    if (isObject(result.error)) {
      const { code, message, data } = result.error as { code: string; message: string; data?: unknown };
      throw new RemoteCallError(id, code, message, data);
    }
    return result;
  }

  async notify(method: string, params: unknown, options: V2CallOptions = {}): Promise<void> {
    this.checkFeatures(options, "notifications/1");
    await this.send({ v: MANIFEST.protocol, kind: "notification", method, params, meta: this.metadata(options) });
  }

  /** Register an async iterable producer; an active call keeps its captured handler. */
  registerStream(name: string, handler: StreamHandler): () => void {
    return registerStreamHandler(this.streamHandlers, name, handler);
  }

  /** Start consuming a negotiated request-stream without knowing its final length. */
  async stream(method: string, params: unknown, options: V2RequestOptions = {}): Promise<IncomingStream> {
    this.checkFeatures(options, "stream/1");
    return this.streams.open(method, params, this.metadata(options), options);
  }

  get streamStats() {
    return this.streams.stats;
  }

  async receive(frame: string, source: string): Promise<void> {
    if (this.closed || !frame.startsWith(`${MANIFEST.carrier.prefix}|p.${this.epoch}.`)) return;
    const message = this.pool.receive(this.epoch, source, frame, "down");
    if (!message) return;
    if (typeof message.kind === "string" && message.kind.startsWith("stream_")) {
      if (this.features.has("stream/1")) this.streams.receive(message, source);
      return;
    }
    if (message.kind === "response") {
      if (typeof message.id === "string" && message.id.startsWith(`a.${this.epoch}.`)) {
        this.pending.get(message.id)?.resolve(message);
      }
      return;
    }
    if (message.kind === "request" && !(message.id as string).startsWith(`p.${this.epoch}.`)) return;
    const method = message.method as string;
    if (this.methods.has(method) || this.methods.size >= (this.options.maxActive ?? 64)) {
      if (message.kind === "request") await this.replyError(message, "LIMIT_EXCEEDED", "ordering group busy");
      return;
    }
    this.methods.add(method);
    const task = this.dispatch(message, source).finally(() => {
      this.methods.delete(method);
      this.tasks.delete(task);
    });
    this.tasks.add(task);
    void task.catch(() => {});
  }

  private async dispatch(message: Message, source: string): Promise<void> {
    if (!isObject(message.params)) {
      if (message.kind === "request") await this.replyError(message, "INVALID_PARAMS", "parameters must be an object");
      return;
    }
    const context = this.context(message, source);
    const result = this.options.dispatch
      ? await this.options.dispatch(message.method as string, message.params, context)
      : await this.options.registry.dispatch(message.method as string, message.params, context);
    if (message.kind === "notification" || this.closed) return;
    if (result.ok === false && isObject(result.error)) {
      const failure = FAILURE_CODES[String(result.error.code)];
      if (failure) {
        await this.replyError(message, failure.code, boundedErrorDetail(result.error.message, failure.fallback));
        return;
      }
    }
    await this.reply(message, { result });
  }

  private context(message: Message, source: string): CapabilityContext {
    const meta = isObject(message.meta) ? message.meta : {};
    const traceId = typeof meta["sdk.trace_id"] === "string" ? meta["sdk.trace_id"] : undefined;
    return {
      caller: { kind: "server", source },
      requestVersion: MANIFEST.negotiation.version_number,
      metadata: meta,
      client: {
        request: (method, params, options = {}) => this.request(method, params, { traceId, ...options }),
        notify: (method, params, options = {}) => this.notify(method, params, { traceId, ...options }),
        stream: (method, params, options = {}) => this.stream(method, params, { traceId, ...options }),
      },
    };
  }

  private replyError(message: Message, code: string, detail: string): Promise<void> {
    return this.reply(message, { error: { code, message: detail } });
  }

  private async reply(message: Message, payload: { result: Message } | { error: Message }): Promise<void> {
    const header = { v: MANIFEST.protocol, kind: "response", id: message.id, meta: message.meta ?? {} };
    try {
      await this.send({ ...header, ...payload });
    } catch (error) {
      let detail: string;
      if (error instanceof CarrierCommandError) {
        detail = boundedErrorDetail(`tell CommandError: ${error.message}`, "tell CommandError");
      } else if (error instanceof V2ProtocolError && "result" in payload) {
        detail = "invalid handler result";
      } else {
        throw error;
      }
      // A partial response may already be in flight. Use a fresh transport ID
      // for one error reply, never replay the handler or recurse on send failure.
      await this.send({ ...header, error: { code: "HANDLER_FAILED", message: detail } });
    }
  }

  /** Wait for admitted handlers; useful for graceful shutdown and tests. */
  async drain(): Promise<void> {
    await Promise.allSettled([...this.tasks, this.streams.drain()]);
  }

  close(): void {
    if (this.closed) return;
    this.closed = true;
    this.streams.close();
    this.options.onClose?.();
    for (const [id, entry] of this.pending) entry.reject(new RequestClosedError("closed", id));
    this.pending.clear();
    this.pool.close(this.epoch);
  }
}
