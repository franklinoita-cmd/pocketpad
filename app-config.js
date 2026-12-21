// Used only inside the Android app. On the laptop server this file is empty.
(function () {
  var cap = window.Capacitor;
  if (!(cap && cap.isNativePlatform && cap.isNativePlatform())) return;

  /* ---------- laptop address ---------- */
  function clean(v) {
    v = String(v || "").trim().replace(/^[a-z]+:\/\//i, "").replace(/\/.*$/, "");
    if (v && v.indexOf(":") === -1) v += ":8080";
    return v;
  }
  var saved = "";
  try { saved = clean(localStorage.getItem("pp_host")); } catch (e) {}
  window.PP_HOST = saved;

  function useHost(h) {
    try { localStorage.setItem("pp_host", h); } catch (e) {}
    window.PP_HOST = h;
    var input = document.getElementById("hostInput");
    if (input) input.value = h.replace(/:8080$/, "");
    flash("Connecting to " + h + "…");
    try { ws.close(); } catch (e) {}
  }

  /* ---------- vibration through the phone's own vibration motor ---------- */
  (function () {
    var H = (cap.Plugins && cap.Plugins.Haptics) || (cap.registerPlugin && cap.registerPlugin("Haptics"));
    if (!H || !H.vibrate) return;
    var timers = [];
    function stop() { timers.forEach(clearTimeout); timers = []; }
    function pulse(ms, at) {
      timers.push(setTimeout(function () {
        try { var p = H.vibrate({ duration: ms }); if (p && p.catch) p.catch(function () {}); } catch (e) {}
      }, at));
    }
    // same behaviour as the browser's navigator.vibrate, so the page code needs no changes
    navigator.vibrate = function (pattern) {
      stop();
      var list = Array.isArray(pattern) ? pattern : [pattern];
      var t = 0;
      for (var i = 0; i < list.length; i++) {
        var d = Math.max(0, +list[i] || 0);
        if (i % 2 === 0) {
          for (var left = d; left > 0; left -= 100) pulse(Math.min(100, left), t + (d - left));
        }
        t += d;
      }
      return true;
    };
  })();

  /* ---------- scan the QR code on the laptop ---------- */
  var scanner = null;

  function loadLib(cb) {
    if (window.jsQR) return cb(true);
    var s = document.createElement("script");
    s.src = "jsQR.js";
    s.onload = function () { cb(!!window.jsQR); };
    s.onerror = function () { cb(false); };
    document.head.appendChild(s);
  }

  function stopScan() {
    if (!scanner) return;
    scanner.on = false;
    try { scanner.stream && scanner.stream.getTracks().forEach(function (t) { t.stop(); }); } catch (e) {}
    scanner.box.remove();
    scanner = null;
  }

  function startScan() {
    if (scanner) return;
    loadLib(function (ok) {
      if (!ok) { flash("Scanner files are missing. Rebuild the app."); return; }
      if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) { flash("The camera is not available in this app."); return; }

      var box = document.createElement("div");
      box.style.cssText = "position:fixed;inset:0;z-index:30;background:#000;display:flex;align-items:center;justify-content:center";
      box.innerHTML =
        '<video playsinline muted style="width:100%;height:100%;object-fit:cover"></video>' +
        '<div style="position:absolute;left:50%;top:50%;width:46vmin;height:46vmin;transform:translate(-50%,-50%);border:.8vmin solid #3fe0a0;border-radius:4vmin;box-shadow:0 0 0 100vmax rgba(0,0,0,.45)"></div>' +
        '<div style="position:absolute;left:0;right:0;top:3vmin;text-align:center;font-size:3.4vmin;font-weight:700;color:#fff">Point the camera at the QR code on your laptop</div>' +
        '<button id="scanClose" class="btn grape" style="position:absolute;right:3vmin;bottom:3vmin;padding:1.6vmin 6vmin;border-radius:99px;font-size:3.2vmin">Cancel</button>';
      document.body.appendChild(box);
      document.getElementById("scanClose").onclick = stopScan;

      var video = box.querySelector("video");
      var canvas = document.createElement("canvas");
      var ctx = canvas.getContext("2d", { willReadFrequently: true });
      var sc = { box: box, on: true, stream: null };
      scanner = sc;

      function tick() {
        if (!sc.on) return;
        if (video.readyState >= 2 && video.videoWidth) {
          var w = Math.min(640, video.videoWidth);
          var h = Math.round(w * video.videoHeight / video.videoWidth);
          canvas.width = w; canvas.height = h;
          ctx.drawImage(video, 0, 0, w, h);
          var img = ctx.getImageData(0, 0, w, h);
          var code = window.jsQR(img.data, w, h, { inversionAttempts: "dontInvert" });
          if (code && code.data) {
            var host = clean(code.data);
            if (/^[\w.-]+:\d+$/.test(host)) { stopScan(); useHost(host); return; }
          }
        }
        setTimeout(tick, 120);
      }

      navigator.mediaDevices.getUserMedia({ video: { facingMode: { ideal: "environment" } }, audio: false })
        .then(function (stream) {
          if (!sc.on) { stream.getTracks().forEach(function (t) { t.stop(); }); return; }
          sc.stream = stream;
          video.srcObject = stream;
          return video.play().then(tick);
        })
        .catch(function () {
          stopScan();
          flash("Camera blocked. Allow the camera for PocketPad in Android settings.");
        });
    });
  }

  /* ---------- the boxes on the settings screen ---------- */
  document.addEventListener("DOMContentLoaded", function () {
    var title = document.querySelector(".hRight h2");
    if (!title) return;
    title.insertAdjacentHTML("afterend",
      '<button class="btn mint" id="scanBtn" style="width:100%;padding:2vmin 0;border-radius:99px;font-size:3.4vmin;margin:1vmin 0 1.4vmin">Scan QR code on laptop</button>' +
      '<div class="row"><span><span class="t">Or type the address</span><span class="d">Shown on the laptop dashboard</span></span></div>' +
      '<div style="display:flex;gap:2vmin;margin-bottom:1.6vmin">' +
      '<input id="hostInput" type="text" inputmode="url" autocapitalize="off" autocorrect="off" spellcheck="false" placeholder="192.168.0.102" style="flex:1">' +
      '<button class="btn mint" id="hostSave" style="padding:1.2vmin 4vmin;border-radius:99px;font-size:3vmin">Connect</button></div>');
    var input = document.getElementById("hostInput");
    input.value = saved.replace(/:8080$/, "");
    document.getElementById("scanBtn").onclick = startScan;
    document.getElementById("hostSave").onclick = function () {
      var h = clean(input.value);
      if (!h) { flash("Scan the QR code, or type the address from the laptop dashboard."); return; }
      input.blur();
      useHost(h);
    };
    if (!saved) flash("Tap Scan QR code to connect to your laptop.");
  });
})();