/* global state */
var state = {
  currentConversationId: null,
  currentMode: 'stream',
  conversations: [],
};

/* DOM helpers */
function $(sel) { return document.querySelector(sel); }
function $$(sel) { return document.querySelectorAll(sel); }
function escapeHtml(text) {
  var div = document.createElement('div');
  div.textContent = text;
  return div.innerHTML;
}

/* Toast */
function toast(msg, type) {
  type = type || 'success';
  var t = document.createElement('div');
  t.className = 'toast ' + type;
  t.textContent = msg;
  document.body.appendChild(t);
  setTimeout(function() { t.remove(); }, 2500);
}

/* Relative time */
function formatRelativeTime(isoStr) {
  var d = new Date(isoStr);
  var now = new Date();
  var diff = now - d;
  var sec = Math.floor(diff / 1000);
  if (sec < 60) return '刚刚';
  var min = Math.floor(sec / 60);
  if (min < 60) return min + '分钟前';
  var hr = Math.floor(min / 60);
  if (hr < 24) return hr + '小时前';
  var days = Math.floor(hr / 24);
  if (days < 7) return days + '天前';
  return d.toLocaleDateString('zh-CN');
}

/* Auto-resize textarea */
function autoResize(el) {
  el.style.height = 'auto';
  el.style.height = Math.min(el.scrollHeight, 160) + 'px';
}

/* Init on DOM ready */
document.addEventListener('DOMContentLoaded', function() {
  loadConversations();
  loadDocs();

  var ta = $('#questionInput');
  ta.addEventListener('input', function() { autoResize(ta); });
  ta.addEventListener('keydown', function(e) {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      sendMessage();
    }
  });

  /* Mode toggle buttons */
  $$('.mode-btn').forEach(function(btn) {
    btn.addEventListener('click', function() {
      var mode = btn.dataset.mode;
      state.currentMode = mode;
      $$('.mode-btn').forEach(function(b) { b.classList.remove('active'); });
      btn.classList.add('active');
    });
  });
});
