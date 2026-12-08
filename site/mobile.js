(function () {
  'use strict';
  var panel = document.getElementById('loadingPanel');
  var start = document.getElementById('startButton');
  var status = document.getElementById('status');
  var progress = document.getElementById('progress');
  var rotate = document.getElementById('rotateNotice');
  var stage = document.getElementById('gameStage');
  var viewport = document.getElementById('viewport');
  var fullscreen = document.getElementById('fullscreenButton');
  var phase = 'idle';
  var loadingTimer = null;
  var lastAdvance = 0;
  var lastProgressValue = -1;
  var touchDevice = navigator.maxTouchPoints > 0 || (window.matchMedia && window.matchMedia('(pointer: coarse)').matches)
    || /(?:^|[?&])touch=1(?:&|$)/.test(window.location.search);

  function resize() {
    var rect = viewport.getBoundingClientRect();
    var style = getComputedStyle(viewport);
    var width = rect.width - parseFloat(style.paddingLeft) - parseFloat(style.paddingRight);
    var height = rect.height - parseFloat(style.paddingTop) - parseFloat(style.paddingBottom);
    var gameWidth = Math.min(width, height * 16 / 9);
    stage.style.width = gameWidth + 'px';
    stage.style.height = gameWidth * 9 / 16 + 'px';
    rotate.hidden = !touchDevice || width >= height;
    if (phase === 'idle') start.disabled = !rotate.hidden;
  }

  function resumeAudio() {
    if (typeof window.earnToDieResumeAudio === 'function') window.earnToDieResumeAudio();
  }

  function fail(error) {
    clearInterval(loadingTimer);
    console.error('Game loading failed', error);
    phase = 'error';
    panel.hidden = false;
    progress.hidden = true;
    status.textContent = 'Loading failed. Check your connection and try again.';
    start.textContent = 'Reload';
    start.disabled = false;
  }

  function requestFullscreen() {
    var element = document.documentElement;
    var request = element.requestFullscreen || element.webkitRequestFullscreen;
    if (!request) return;
    try {
      Promise.resolve(request.call(element)).then(function () {
        if (screen.orientation && screen.orientation.lock) return screen.orientation.lock('landscape');
      }).catch(function () {});
    } catch (error) { console.info('Fullscreen unavailable', error); }
  }

  start.addEventListener('click', function () {
    if (phase === 'error' || start.dataset.retry) { window.location.reload(); return; }
    if (phase === 'ready') {
      resumeAudio();
      panel.hidden = true;
      fullscreen.hidden = true;
      phase = 'playing';
      var canvas = stage.querySelector('canvas');
      if (canvas) canvas.focus();
      return;
    }
    if (phase !== 'idle' || !rotate.hidden) return;
    phase = 'loading';
    start.disabled = true;
    progress.hidden = false;
    status.textContent = 'Loading game... 0%';
    lastAdvance = Date.now();
    loadingTimer = setInterval(function () {
      if (phase === 'loading' && Date.now() - lastAdvance > 90000) {
        status.textContent = 'Loading is taking longer. Keep waiting or reload.';
        start.dataset.retry = 'true';
        start.textContent = 'Reload';
        start.disabled = false;
      }
    }, 2000);
    try {
      if (!window.UnityLoader) throw new Error('Game loader is unavailable');
      // Bound the drawing buffer on dense phone screens without stretching the UI.
      window.earnToDieInstance = UnityLoader.instantiate('unityContainer', document.body.dataset.buildUrl, {
        onerror: fail,
        compatibilityCheck: function (game, success, failure) {
          if (UnityLoader.SystemInfo.hasWebGL) success();
          else { fail('WebGL unavailable'); if (failure) failure(); }
        },
        onProgress: function (game, value) {
          if (phase === 'error') return;
          if (value > lastProgressValue) {
            lastProgressValue = value;
            lastAdvance = Date.now();
            delete start.dataset.retry;
            if (phase === 'loading') start.disabled = true;
          }
          progress.value = value;
          status.textContent = 'Loading game... ' + Math.round(value * 100) + '%';
          if (value >= 1 && phase === 'loading') {
            phase = 'ready';
            clearInterval(loadingTimer);
            start.disabled = false;
            start.textContent = 'Enter Game';
            status.textContent = 'Ready. Tap Enter Game to enable sound.';
          }
          resize();
        },
        Module: {
          devicePixelRatio: Math.min(window.devicePixelRatio || 1, 1.5),
          onAbort: fail,
          errorhandler: function (message) { fail(message); return true; },
          printErr: function (message) { console.error(message); }
        }
      });
    } catch (error) { fail(error); }
  });
  fullscreen.addEventListener('click', function () { resumeAudio(); requestFullscreen(); });
  document.addEventListener('pointerdown', resumeAudio, {passive:true});
  document.addEventListener('touchend', resumeAudio, {passive:true});
  document.addEventListener('contextmenu', function (event) { event.preventDefault(); });
  window.addEventListener('resize', resize);
  window.addEventListener('orientationchange', resize);
  window.addEventListener('offline', function () { if (phase === 'loading') fail('Network is offline'); });
  if (window.visualViewport) window.visualViewport.addEventListener('resize', resize);
  fullscreen.hidden = !(document.documentElement.requestFullscreen || document.documentElement.webkitRequestFullscreen);
  resize();
})();
