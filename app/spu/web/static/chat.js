// Chat page: sends the question to /api/chat and shows the answer as plain text (never as HTML).
(function () {
  "use strict";
  var form = document.getElementById("chat-form");
  if (!form) { return; }
  var input = document.getElementById("chat-input");
  var log = document.getElementById("chat-log");
  var send = document.getElementById("chat-send");
  var history = [];

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) { e.className = cls; }
    if (text) { e.textContent = text; }
    return e;
  }

  function safeHref(url) {
    return (url.charAt(0) === "/" && url.charAt(1) !== "/") || /^https?:\/\//.test(url) ? url : null;
  }

  function add(role, text, sources) {
    var box = el("div", "msg " + role);
    text.split("\n").forEach(function (line) { if (line.trim()) { box.appendChild(el("p", null, line)); } });
    if (sources && sources.length) {
      var list = el("ol", "msg-src");
      sources.forEach(function (s) {
        var li = el("li");
        var href = safeHref(s.url);
        if (href) {
          var a = el("a", null, s.title);
          a.href = href;
          li.appendChild(a);
        } else {
          li.textContent = s.title;
        }
        list.appendChild(li);
      });
      box.appendChild(list);
    }
    log.appendChild(box);
    box.scrollIntoView({ block: "end" });
    return box;
  }

  function ask(question) {
    question = question.trim();
    if (!question) { return; }
    add("user", question);
    input.value = "";
    send.disabled = true;
    var wait = add("bot pending", "กำลังหาคำตอบ...");
    fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      credentials: "same-origin",
      body: JSON.stringify({ message: question, history: history })
    }).then(function (r) {
      if (r.status === 429) { throw new Error("ถามถี่เกินไป รอสักครู่แล้วลองใหม่"); }
      if (!r.ok) { throw new Error("ระบบตอบไม่ได้ในตอนนี้ ลองใหม่อีกครั้ง"); }
      return r.json();
    }).then(function (d) {
      wait.remove();
      add("bot", d.answer, d.sources);
      history.push({ role: "user", content: question }, { role: "assistant", content: d.answer });
      history = history.slice(-8);
    }).catch(function (e) {
      wait.remove();
      add("bot error", e.message || "เกิดข้อผิดพลาด");
    }).then(function () {
      send.disabled = false;
      input.focus();
    });
  }

  form.addEventListener("submit", function (e) { e.preventDefault(); ask(input.value); });
  input.addEventListener("keydown", function (e) {
    if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); ask(input.value); }
  });
  document.querySelectorAll("#chat-suggest .chip").forEach(function (b) {
    b.addEventListener("click", function () { ask(b.textContent); });
  });
})();
