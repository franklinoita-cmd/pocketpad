// Used only inside the Android app. On the laptop server this file is empty.
(function () {
  var cap = window.Capacitor;
  if (!(cap && cap.isNativePlatform && cap.isNativePlatform())) return;

  function clean(v) {
    v = String(v || "").trim().replace(/^[a-z]+:\/\//i, "").replace(/\/.*$/, "");
    if (v && v.indexOf(":") === -1) v += ":8080";
    return v;
  }
  var saved = "";
  try { saved = clean(localStorage.getItem("pp_host")); } catch (e) {}
  window.PP_HOST = saved;

  document.addEventListener("DOMContentLoaded", function () {
    var title = document.querySelector(".hRight h2");
    if (!title) return;
    title.insertAdjacentHTML("afterend",
      '<div class="row"><span><span class="t">Laptop address</span><span class="d">Shown on the laptop dashboard</span></span></div>' +
      '<div style="display:flex;gap:2vmin;margin-bottom:1.6vmin">' +
      '<input id="hostInput" type="text" inputmode="url" autocapitalize="off" autocorrect="off" spellcheck="false" placeholder="192.168.0.102" style="flex:1">' +
      '<button class="btn mint" id="hostSave" style="padding:1.2vmin 4vmin;border-radius:99px;font-size:3vmin">Connect</button></div>');
    var input = document.getElementById("hostInput");
    input.value = saved.replace(/:8080$/, "");
    document.getElementById("hostSave").onclick = function () {
      var h = clean(input.value);
      if (!h) { flash("Type the address shown on your laptop dashboard."); return; }
      try { localStorage.setItem("pp_host", h); } catch (e) {}
      window.PP_HOST = h;
      input.blur();
      flash("Connecting to " + h + "…");
      try { ws.close(); } catch (e) {}
    };
  });
})();