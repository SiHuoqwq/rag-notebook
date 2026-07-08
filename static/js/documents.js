var fileInput = null;

function triggerUpload() {
  if (!fileInput) {
    fileInput = document.createElement('input');
    fileInput.type = 'file';
    fileInput.accept = '.pdf,.docx,.md,.txt';
    fileInput.multiple = true;
    fileInput.onchange = function() { uploadFiles(fileInput); };
  }
  fileInput.click();
}

function showProgress() {
  var bar = document.getElementById('progressBar');
  if (!bar) {
    bar = document.createElement('div');
    bar.id = 'progressBar';
    bar.className = 'progress-bar';
    document.body.appendChild(bar);
  }
  bar.style.width = '60%';
}

function hideProgress(ok) {
  var bar = document.getElementById('progressBar');
  if (!bar) return;
  bar.style.width = ok ? '100%' : '0';
  setTimeout(function() { if (bar.parentNode) bar.parentNode.removeChild(bar); }, 400);
}

async function uploadFiles(input) {
  var files = input.files;
  if (!files || files.length === 0) return;

  for (var i = 0; i < files.length; i++) {
    var form = new FormData();
    form.append('file', files[i]);
    showProgress();
    try {
      var r = await fetch('/api/v1/documents/upload', { method: 'POST', body: form });
      if (!r.ok) throw new Error((await r.json()).detail);
      var d = await r.json();
      hideProgress(true);
      toast(d.filename + ' 上传成功，' + d.chunk_count + ' 个文本块');
      loadDocs();
    } catch(e) {
      hideProgress(false);
      toast(e.message, 'error');
    }
  }
  input.value = '';
}

async function loadDocs() {
  try {
    var r = await fetch('/api/v1/documents');
    var d = await r.json();
    renderDocCards(d.documents);
  } catch(e) { /* ignore */ }
}

function docIcon(filename) {
  var ext = filename.split('.').pop().toLowerCase();
  var map = { pdf: '📑', docx: '📝', md: '📋', txt: '📃' };
  return map[ext] || '📄';
}

function renderDocCards(docs) {
  var el = document.getElementById('docList');
  if (!docs || docs.length === 0) {
    el.innerHTML = '<div class="empty-state"><div class="empty-icon">📂</div>暂无文档</div>';
    return;
  }
  el.innerHTML = docs.map(function(doc) {
    return '<div class="doc-card" id="doc-' + doc.id + '">' +
      '<span class="doc-del" onclick="event.stopPropagation();deleteDoc(\'' + doc.id + '\')">✕</span>' +
      '<div class="doc-header">' +
        '<span class="doc-icon">' + docIcon(doc.filename) + '</span>' +
        '<span class="doc-name" title="' + escapeHtml(doc.filename) + '">' + escapeHtml(doc.filename) + '</span>' +
      '</div>' +
      '<div class="doc-meta">' +
        '<span>' + doc.chunk_count + ' 块</span>' +
        '<span>' + formatRelativeTime(doc.created_at) + '</span>' +
      '</div>' +
    '</div>';
  }).join('');
}

async function deleteDoc(id) {
  try {
    await fetch('/api/v1/documents/' + id, { method: 'DELETE' });
    toast('文档已删除');
    loadDocs();
  } catch(e) { toast('删除失败', 'error'); }
}
