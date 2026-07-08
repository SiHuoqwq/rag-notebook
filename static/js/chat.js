async function sendMessage() {
  var input = document.getElementById('questionInput');
  var btn = document.getElementById('sendBtn');
  var status = document.getElementById('status');
  var q = input.value.trim();
  if (!q) return;

  /* auto-create conversation if none selected */
  if (!state.currentConversationId) {
    await createConversationSilent();
  }

  renderMessage('user', q, null);
  input.value = '';
  autoResize(input);
  btn.disabled = true;

  if (state.currentMode === 'stream') {
    await handleStream(q, status);
  } else if (state.currentMode === 'agent') {
    await handleAgent(q, status);
  } else {
    await handleNormal(q, status);
  }

  btn.disabled = false;
  status.textContent = '';
  input.focus();
  loadConversations();
}

async function createConversationSilent() {
  try {
    var r = await fetch('/api/v1/conversations', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ title: '新对话', mode: state.currentMode }),
    });
    var d = await r.json();
    state.currentConversationId = d.id;
    updateHeader(d.title);
    /* remove welcome message */
    var msgs = document.getElementById('messages');
    var welcome = msgs.querySelector('.msg.assistant');
    if (welcome && welcome.textContent.indexOf('RAG NoteBook') > -1) {
      welcome.remove();
    }
  } catch(e) { /* proceed without conversation */ }
}

function renderMessage(role, content, sources) {
  var el = document.getElementById('messages');
  var div = document.createElement('div');
  div.className = 'msg ' + role;

  var avatarEmoji = role === 'user' ? '👤' : '🤖';

  var bubbleContent;
  if (role === 'assistant' && typeof marked !== 'undefined') {
    bubbleContent = marked.parse(content);
    /* add copy buttons to code blocks after render */
    setTimeout(function() {
      div.querySelectorAll('pre').forEach(function(pre) {
        if (pre.querySelector('.copy-btn')) return;
        var btn = document.createElement('button');
        btn.className = 'copy-btn';
        btn.textContent = '复制';
        btn.onclick = function() {
          var code = pre.querySelector('code');
          var text = code ? code.textContent : pre.textContent;
          navigator.clipboard.writeText(text).then(function() {
            btn.textContent = '已复制!';
            setTimeout(function() { btn.textContent = '复制'; }, 1500);
          });
        };
        pre.appendChild(btn);
      });
    }, 0);
  } else {
    bubbleContent = escapeHtml(content).replace(/\n/g, '<br>');
  }

  div.innerHTML =
    '<div class="avatar">' + avatarEmoji + '</div>' +
    '<div class="bubble">' + bubbleContent + '</div>';

  el.appendChild(div);
  el.scrollTop = el.scrollHeight;

  if (sources && sources.length) {
    addSources(div, sources);
  }

  return div;
}

function addSources(div, sources) {
  var bubble = div.querySelector('.bubble');
  var html =
    '<details class="sources">' +
      '<summary>📎 参考来源 (' + sources.length + '条)</summary>' +
      sources.map(function(s) {
        return '<div class="source-item"><b>' + escapeHtml(s.document_name) + '</b> (相关度: ' + (s.score * 100).toFixed(0) + '%)<br>' + escapeHtml(s.content) + '</div>';
      }).join('') +
    '</details>';
  bubble.innerHTML += html;
}

async function handleNormal(q, status) {
  status.innerHTML = '<span style="color:#7c3aed">思考中...</span>';
  try {
    var body = { question: q };
    if (state.currentConversationId) body.conversation_id = state.currentConversationId;
    var r = await fetch('/api/v1/qa/ask', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });
    var d = await r.json();
    renderMessage('assistant', d.answer, d.sources);
  } catch(e) {
    renderMessage('assistant', '抱歉，请求失败：' + e.message, null);
  }
}

async function handleStream(q, status) {
  status.innerHTML = '<span style="color:#7c3aed">检索中...</span>';
  var div = renderMessage('assistant', '', null);
  var bubble = div.querySelector('.bubble');
  bubble.classList.add('streaming-cursor');
  var sourceItems = [];

  try {
    var body = { question: q };
    if (state.currentConversationId) body.conversation_id = state.currentConversationId;
    var r = await fetch('/api/v1/qa/ask/stream', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });
    var reader = r.body.getReader();
    var decoder = new TextDecoder();
    var buf = '';
    var rawAnswer = '';

    while (true) {
      var result = await reader.read();
      if (result.done) break;
      buf += decoder.decode(result.value, { stream: true });
      var lines = buf.split('\n');
      buf = lines.pop();
      for (var i = 0; i < lines.length; i++) {
        var line = lines[i];
        if (line.startsWith('event: ')) {
          var evt = line.replace('event: ', '');
          var nextLine = lines[i + 1];
          if (nextLine && nextLine.startsWith('data: ')) {
            try {
              var data = JSON.parse(nextLine.slice(6));
              if (evt === 'token') {
                rawAnswer += data.text;
                if (typeof marked !== 'undefined') {
                  bubble.innerHTML = marked.parse(rawAnswer);
                } else {
                  bubble.textContent += data.text;
                }
              }
              if (evt === 'done') { sourceItems = data.sources || []; status.textContent = ''; }
              if (data.msg) status.textContent = data.msg;
            } catch(e) {}
            i++;
          }
        }
      }
    }
    bubble.classList.remove('streaming-cursor');
    if (sourceItems.length) {
      if (typeof marked !== 'undefined') {
        bubble.innerHTML = marked.parse(rawAnswer);
      }
      addSources(div, sourceItems);
    }
  } catch(e) {
    bubble.classList.remove('streaming-cursor');
    bubble.textContent = '抱歉，请求失败：' + e.message;
  }
}

async function handleAgent(q, status) {
  status.innerHTML = '<span style="color:#7c3aed">Agent 分析中...</span>';
  try {
    var body = { question: q };
    if (state.currentConversationId) body.conversation_id = state.currentConversationId;
    var r = await fetch('/api/v1/qa/agent', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });
    var d = await r.json();
    renderMessage('assistant', d.answer, null);
  } catch(e) {
    renderMessage('assistant', '抱歉，Agent 请求失败：' + e.message, null);
  }
}
