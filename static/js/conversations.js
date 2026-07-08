async function loadConversations() {
  try {
    var r = await fetch('/api/v1/conversations');
    var d = await r.json();
    state.conversations = d.conversations;
    renderConversationList(d.conversations);
  } catch(e) { /* ignore */ }
}

function renderConversationList(convs) {
  var el = document.getElementById('convList');
  if (!convs || convs.length === 0) {
    el.innerHTML = '<div class="empty-state" style="padding:12px;font-size:12px">暂无对话</div>';
    return;
  }
  el.innerHTML = convs.map(function(c) {
    var activeClass = c.id === state.currentConversationId ? ' active' : '';
    return '<div class="conv-item' + activeClass + '" onclick="selectConversation(\'' + c.id + '\')">' +
      '<div class="conv-info">' +
        '<div class="conv-title">' + escapeHtml(c.title) + '</div>' +
        '<div class="conv-time">' + formatRelativeTime(c.updated_at) + '</div>' +
      '</div>' +
      '<span class="conv-del" onclick="event.stopPropagation();deleteConversation(\'' + c.id + '\')">✕</span>' +
    '</div>';
  }).join('');
}

async function createConversation() {
  try {
    var r = await fetch('/api/v1/conversations', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ title: '新对话', mode: state.currentMode }),
    });
    var d = await r.json();
    state.currentConversationId = d.id;
    loadConversations();
    clearMessages();
    updateHeader(d.title);
  } catch(e) { toast('创建对话失败', 'error'); }
}

async function selectConversation(id) {
  try {
    state.currentConversationId = id;
    var r = await fetch('/api/v1/conversations/' + id);
    var d = await r.json();
    clearMessages();
    d.messages.forEach(function(m) {
      renderMessage(m.role, m.content, m.sources);
    });
    updateHeader(d.title);
    renderConversationList(state.conversations);
  } catch(e) { toast('加载对话失败', 'error'); }
}

async function deleteConversation(id) {
  try {
    await fetch('/api/v1/conversations/' + id, { method: 'DELETE' });
    toast('对话已删除');
    if (state.currentConversationId === id) {
      state.currentConversationId = null;
      clearMessages();
      updateHeader(null);
    }
    loadConversations();
  } catch(e) { toast('删除失败', 'error'); }
}

async function updateConversationTitle(id, title) {
  try {
    await fetch('/api/v1/conversations/' + id, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ title: title }),
    });
    loadConversations();
  } catch(e) { /* ignore */ }
}

function updateHeader(title) {
  var el = document.getElementById('headerTitle');
  if (title) {
    el.value = title;
    el.style.display = '';
  } else {
    el.value = '';
    el.placeholder = 'RAG NoteBook';
  }
}

function clearMessages() {
  var el = document.getElementById('messages');
  el.innerHTML = '';
  showWelcome();
}

function showWelcome() {
  var el = document.getElementById('messages');
  var div = document.createElement('div');
  div.className = 'msg assistant';
  div.innerHTML =
    '<div class="avatar">🤖</div>' +
    '<div class="bubble">你好！我是 RAG NoteBook 智能笔记助手。<br>你可以先上传一些文档，然后向我提问。<br>支持 PDF、DOCX、MD、TXT 格式。</div>';
  el.appendChild(div);
}

/* header title inline edit */
document.addEventListener('DOMContentLoaded', function() {
  var titleInput = document.getElementById('headerTitle');
  if (!titleInput) return;
  titleInput.addEventListener('blur', function() {
    if (state.currentConversationId && titleInput.value.trim()) {
      updateConversationTitle(state.currentConversationId, titleInput.value.trim());
    }
  });
  titleInput.addEventListener('keydown', function(e) {
    if (e.key === 'Enter') { titleInput.blur(); }
  });
});
