(() => {
  const zh = document.documentElement.lang === 'zh';
  const endpoint = document.querySelector('[data-endpoint]').dataset.endpoint;
  const name = 'mcbe-ws-sdk';
  const config = btoa(JSON.stringify({ url: endpoint }));
  document.querySelector('#cursor-install').href =
    `cursor://anysphere.cursor-deeplink/mcp/install?name=${name}&config=${encodeURIComponent(config)}`;
  document.querySelector('#vscode-install').href =
    'vscode:mcp/install?' + encodeURIComponent(JSON.stringify({ name, type: 'http', url: endpoint }));

  document.addEventListener('click', event => {
    for (const menu of document.querySelectorAll('.dropdown[open]')) {
      if (!menu.contains(event.target) || event.target.closest('a')) menu.open = false;
    }
  });
  document.addEventListener('keydown', event => {
    if (event.key === 'Escape') {
      const menu = document.querySelector('.dropdown[open]');
      if (menu) {
        menu.open = false;
        menu.querySelector('summary').focus();
      }
    }
  });

  const notice = document.createElement('div');
  notice.className = 'copy-notice';
  notice.setAttribute('role', 'status');
  document.body.append(notice);
  let timeout;
  for (const button of document.querySelectorAll('[data-copy]')) {
    button.addEventListener('click', async () => {
      let text = endpoint;
      try {
        if (button.dataset.copy === 'markdown') {
          const response = await fetch('index.md');
          if (!response.ok) throw new Error(response.statusText);
          text = await response.text();
        } else if (button.dataset.copy === 'python') {
          text = document.querySelector('.editor code').textContent;
        }
        await navigator.clipboard.writeText(text);
        notice.textContent = zh ? '已复制' : 'Copied';
      } catch {
        notice.textContent = zh ? '复制失败，请检查剪贴板权限或网络' : 'Copy failed. Check clipboard access or your connection.';
      }
      clearTimeout(timeout);
      timeout = setTimeout(() => notice.textContent = '', 2500);
    });
  }

  const flow = document.querySelector('.flow');
  if (!flow) return;
  const control = flow.querySelector('#playback');
  const events = flow.querySelectorAll('.transcript code');
  // The moving packet is the clock: a paused tab or demo can't drift from its transcript.
  let step = 0;
  flow.addEventListener('animationiteration', event => {
    if (event.animationName !== 'packet') return;
    events[step].hidden = true;
    step = (step + 1) % events.length;
    events[step].hidden = false;
    flow.classList.toggle('downlink', step === 1);
  });
  function pause(paused) {
    flow.classList.toggle('paused', paused);
    control.title = paused ? (zh ? '播放' : 'Play') : (zh ? '暂停' : 'Pause');
    control.setAttribute('aria-label', control.title);
  }
  pause(matchMedia('(prefers-reduced-motion: reduce)').matches);
  control.addEventListener('click', () => pause(!flow.classList.contains('paused')));
})();
