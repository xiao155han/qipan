/* 棋盘前端：只管画和点，规则全在服务端。
   支持五子棋（网格 + 圆子）和象棋（九路十行 + 汉字棋子）。 */
const $ = (id) => document.getElementById(id);
const canvas = $('board');
const ctx = canvas.getContext('2d');

const PIECE_CHAR = {
  1: ['帅', '将'], 2: ['仕', '士'], 3: ['相', '象'],
  4: ['马', '马'], 5: ['车', '车'], 6: ['炮', '炮'], 7: ['兵', '卒'],
};

const state = {
  id: null,
  game: 'gomoku',
  data: null,
  legal: [],
  sel: null,
  busy: false,
  hover: null,
  lastThink: 0,
  lastFrom: null,
  paused: false,
  autoWanted: false,
};

const API = (p, body) => fetch(p, {
  method: body ? 'POST' : 'GET',
  headers: body ? { 'Content-Type': 'application/json' } : undefined,
  body: body ? JSON.stringify(body) : undefined,
}).then(async (r) => {
  const j = await r.json();
  if (!r.ok) throw new Error(j.error || '出错了');
  return j;
});

/* ---------- 几何 ---------- */
function geom() {
  const d = state.data;
  const cols = d ? d.width : 15;
  const rows = d ? d.height : 15;
  const pad = (d && d.game === 'go') ? 52 : 40;
  // 棋盘尽量占满宽度预算；纵向留高一点，别顶到屏幕
  const cell = Math.min((860 - pad * 2) / (cols - 1), (900 - pad * 2) / (rows - 1));
  const W = Math.round(pad * 2 + cell * (cols - 1));
  const H = Math.round(pad * 2 + cell * (rows - 1));
  return { cols, rows, pad, cell, W, H };
}

/* ---------- 画 ---------- */
function draw() {
  const d = state.data;
  if (!d) return;
  const { cols, rows, pad, cell, W, H } = geom();
  if (canvas.width !== W || canvas.height !== H) {
    canvas.width = W; canvas.height = H;
  }

  ctx.clearRect(0, 0, W, H);
  if (d.game === 'xiangqi') drawXiangqiBoard(pad, cell, cols, rows, W, H);
  else if (d.game === 'junqi') drawJunqiBoard(pad, cell, cols, rows, W, H);
  else if (d.game === 'go') drawGoBoard(pad, cell, cols, rows, W, H);
  else drawGomokuBoard(pad, cell, cols, rows, W, H);

  if (d.game === 'go') {
    const r = cell * 0.46;
    for (let y = 0; y < rows; y++) {
      for (let x = 0; x < cols; x++) {
        const v = d.board[y][x];
        if (v) stone(pad + x * cell, pad + y * cell, r, v);
      }
    }
    if (d.ko) {
      const [kx, ky] = d.ko;
      ctx.beginPath();
      ctx.rect(pad + kx * cell - cell * 0.18, pad + ky * cell - cell * 0.18,
               cell * 0.36, cell * 0.36);
      ctx.strokeStyle = 'rgba(200,60,50,.75)';
      ctx.lineWidth = 2;
      ctx.stroke();
    }
    if (d.last_move) {
      const [x, y] = d.last_move;
      ctx.beginPath();
      ctx.arc(pad + x * cell, pad + y * cell, r * 0.3, 0, Math.PI * 2);
      ctx.fillStyle = d.board[y][x] === 1 ? '#e8c07a' : '#c0392b';
      ctx.fill();
    }
    if (state.hover && !isOver() && !state.busy) {
      const [x, y] = state.hover;
      if (!d.board[y][x]) {
        ctx.beginPath();
        ctx.arc(pad + x * cell, pad + y * cell, r, 0, Math.PI * 2);
        ctx.fillStyle = 'rgba(20,12,6,.22)';
        ctx.fill();
      }
    }
  } else if (d.game === 'junqi') {
    if (state.sel) {
      const [sx, sy] = state.sel;
      ctx.beginPath();
      ctx.arc(pad + sx * cell, pad + sy * cell, cell * 0.46, 0, Math.PI * 2);
      ctx.strokeStyle = 'rgba(255,215,120,.95)';
      ctx.lineWidth = 3;
      ctx.stroke();
    }
    for (const m of state.legal) {
      if (state.sel && m[0] === state.sel[0] && m[1] === state.sel[1]) {
        const [tx, ty] = [m[2], m[3]];
        ctx.beginPath();
        ctx.arc(pad + tx * cell, pad + ty * cell, cell * 0.14, 0, Math.PI * 2);
        ctx.fillStyle = 'rgba(40,120,70,.55)';
        ctx.fill();
      }
    }
    for (let y = 0; y < rows; y++) {
      for (let x = 0; x < cols; x++) {
        const v = d.board[y][x];
        if (v) drawJqPiece(pad + x * cell, pad + y * cell, cell, v);
      }
    }
    if (d.last_move) {
      const [x, y] = d.last_move;
      ctx.beginPath();
      ctx.arc(pad + x * cell, pad + y * cell, cell * 0.5, 0, Math.PI * 2);
      ctx.strokeStyle = 'rgba(216,177,102,.9)';
      ctx.lineWidth = 2;
      ctx.stroke();
    }
  } else if (d.game === 'xiangqi') {
    // 选中格与可走点
    if (state.sel) {
      const [sx, sy] = state.sel;
      ctx.beginPath();
      ctx.arc(pad + sx * cell, pad + sy * cell, cell * 0.46, 0, Math.PI * 2);
      ctx.strokeStyle = 'rgba(255,215,120,.95)';
      ctx.lineWidth = 3;
      ctx.stroke();
    }
    for (const m of state.legal) {
      if (state.sel && m[0] === state.sel[0] && m[1] === state.sel[1]) {
        const [tx, ty] = [m[2], m[3]];
        ctx.beginPath();
        ctx.arc(pad + tx * cell, pad + ty * cell, cell * 0.16, 0, Math.PI * 2);
        ctx.fillStyle = 'rgba(40,120,70,.55)';
        ctx.fill();
      }
    }
    for (let y = 0; y < rows; y++) {
      for (let x = 0; x < cols; x++) {
        const v = d.board[y][x];
        if (v) drawXqPiece(pad + x * cell, pad + y * cell, cell, v);
      }
    }
    if (d.last_move) {
      const [x, y] = d.last_move;
      ctx.beginPath();
      ctx.arc(pad + x * cell, pad + y * cell, cell * 0.5, 0, Math.PI * 2);
      ctx.strokeStyle = 'rgba(216,177,102,.9)';
      ctx.lineWidth = 2;
      ctx.stroke();
    }
  } else {
    const r = cell * 0.42;
    for (let y = 0; y < rows; y++) {
      for (let x = 0; x < cols; x++) {
        const v = d.board[y][x];
        if (v) stone(pad + x * cell, pad + y * cell, r, v);
      }
    }
    if (d.last_move) {
      const [x, y] = d.last_move;
      ctx.beginPath();
      ctx.arc(pad + x * cell, pad + y * cell, r * 0.32, 0, Math.PI * 2);
      ctx.fillStyle = d.board[y][x] === 1 ? '#e8c07a' : '#c0392b';
      ctx.fill();
    }
    if (state.hover && !isOver() && !state.busy) {
      const [x, y] = state.hover;
      if (!d.board[y][x]) {
        ctx.beginPath();
        ctx.arc(pad + x * cell, pad + y * cell, r, 0, Math.PI * 2);
        ctx.fillStyle = 'rgba(20,12,6,.22)';
        ctx.fill();
      }
    }
  }
}

function wood(W, H) {
  const g = ctx.createLinearGradient(0, 0, W, H);
  g.addColorStop(0, '#c08a52');
  g.addColorStop(.5, '#b9834b');
  g.addColorStop(1, '#a5713d');
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, W, H);
  ctx.save();
  ctx.globalAlpha = .05;
  for (let i = 0; i < H / 12; i++) {
    ctx.beginPath();
    ctx.moveTo(0, i * 12 + Math.sin(i) * 4);
    ctx.bezierCurveTo(W * .3, i * 12 + 8, W * .7, i * 12 - 6, W, i * 12 + 3);
    ctx.strokeStyle = '#000';
    ctx.stroke();
  }
  ctx.restore();
}

function drawGomokuBoard(pad, cell, cols, rows, W, H) {
  wood(W, H);
  ctx.strokeStyle = 'rgba(60,38,20,.85)';
  ctx.lineWidth = 1;
  for (let i = 0; i < rows; i++) {
    const p = pad + i * cell;
    ctx.beginPath(); ctx.moveTo(pad, p); ctx.lineTo(W - pad, p); ctx.stroke();
  }
  for (let i = 0; i < cols; i++) {
    const p = pad + i * cell;
    ctx.beginPath(); ctx.moveTo(p, pad); ctx.lineTo(p, H - pad); ctx.stroke();
  }
  if (cols === 15 && rows === 15) {
    ctx.fillStyle = 'rgba(50,30,14,.9)';
    for (const [x, y] of [[3,3],[11,3],[7,7],[3,11],[11,11]]) {
      ctx.beginPath();
      ctx.arc(pad + x * cell, pad + y * cell, 3.2, 0, Math.PI * 2);
      ctx.fill();
    }
  }
}

function drawGoBoard(pad, cell, cols, rows, W, H) {
  wood(W, H);
  ctx.strokeStyle = 'rgba(60,38,20,.9)';
  ctx.lineWidth = 1.2;
  for (let i = 0; i < rows; i++) {
    const p = pad + i * cell;
    ctx.beginPath(); ctx.moveTo(pad, p); ctx.lineTo(W - pad, p); ctx.stroke();
  }
  for (let i = 0; i < cols; i++) {
    const p = pad + i * cell;
    ctx.beginPath(); ctx.moveTo(p, pad); ctx.lineTo(p, H - pad); ctx.stroke();
  }

  // 星位（标准：9 路 5 个、13 路 5 个、19 路 9 个）
  const stars = cols === 9 ? [[2,2],[6,2],[4,4],[2,6],[6,6]]
    : cols === 13 ? [[3,3],[9,3],[6,6],[3,9],[9,9]]
    : [[3,3],[9,3],[15,3],[3,9],[9,9],[15,9],[3,15],[9,15],[15,15]];
  ctx.fillStyle = 'rgba(50,30,14,.9)';
  for (const [x, y] of stars) {
    ctx.beginPath();
    ctx.arc(pad + x * cell, pad + y * cell, Math.max(2.5, cell * 0.075), 0, Math.PI * 2);
    ctx.fill();
  }

  // 坐标：横 A..T（跳过 I），纵 19..1（从上往下）
  const letters = 'ABCDEFGHJKLMNOPQRST';
  ctx.fillStyle = 'rgba(58,36,18,.62)';
  ctx.font = `${Math.round(cell * 0.42)}px "Microsoft YaHei",sans-serif`;
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  for (let x = 0; x < cols; x++) {
    const lx = pad + x * cell;
    ctx.fillText(letters[x], lx, pad - cell * 0.52);
    ctx.fillText(letters[x], lx, H - pad + cell * 0.52);
  }
  for (let y = 0; y < rows; y++) {
    const num = String(rows - y);
    const ly = pad + y * cell;
    ctx.fillText(num, pad - cell * 0.55, ly);
    ctx.fillText(num, W - pad + cell * 0.55, ly);
  }
}

function drawXiangqiBoard(pad, cell, cols, rows, W, H) {
  wood(W, H);
  const x0 = pad, x1 = pad + (cols - 1) * cell;
  const y0 = pad, y1 = pad + (rows - 1) * cell;
  const riverY = y0 + 4 * cell;          // 河界上沿（第 4 行）
  const riverY2 = y0 + 5 * cell;

  ctx.strokeStyle = 'rgba(58,36,18,.9)';
  ctx.lineWidth = 1.4;

  // 横线：河界那两条断开（两侧边线除外）
  for (let r = 0; r < rows; r++) {
    const y = y0 + r * cell;
    if (r === 4 || r === 5) {
      ctx.beginPath(); ctx.moveTo(x0, y); ctx.lineTo(x0 + cell, y); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(x1 - cell, y); ctx.lineTo(x1, y); ctx.stroke();
    } else {
      ctx.beginPath(); ctx.moveTo(x0, y); ctx.lineTo(x1, y); ctx.stroke();
    }
  }
  // 竖线
  for (let c = 0; c < cols; c++) {
    const x = x0 + c * cell;
    if (c === 0 || c === cols - 1) {
      ctx.beginPath(); ctx.moveTo(x, y0); ctx.lineTo(x, y1); ctx.stroke();
    } else {
      ctx.beginPath(); ctx.moveTo(x, y0); ctx.lineTo(x, riverY); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(x, riverY2); ctx.lineTo(x, y1); ctx.stroke();
    }
  }
  // 外框
  ctx.lineWidth = 3;
  ctx.strokeRect(x0 - 6, y0 - 6, (x1 - x0) + 12, (y1 - y0) + 12);
  ctx.lineWidth = 1.4;

  // 九宫斜线
  for (const top of [0, 7]) {
    const ya = y0 + top * cell, yb = y0 + (top + 2) * cell;
    ctx.beginPath();
    ctx.moveTo(x0 + 3 * cell, ya); ctx.lineTo(x0 + 5 * cell, yb); ctx.stroke();
    ctx.beginPath();
    ctx.moveTo(x0 + 5 * cell, ya); ctx.lineTo(x0 + 3 * cell, yb); ctx.stroke();
  }

  // 楚河汉界
  ctx.save();
  ctx.fillStyle = 'rgba(58,36,18,.55)';
  ctx.font = `${Math.round(cell * 0.52)}px "KaiTi","STKaiti","Microsoft YaHei",serif`;
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.fillText('楚 河', x0 + 2.2 * cell, (riverY + riverY2) / 2);
  ctx.fillText('漢 界', x0 + 5.8 * cell, (riverY + riverY2) / 2);
  ctx.restore();
}

const JQ_NAME = {  1: '司令', 2: '军长', 3: '师长', 4: '旅长', 5: '团长', 6: '营长',
  7: '连长', 8: '排长', 9: '工兵', 10: '地雷', 11: '炸弹', 12: '军旗',
};
const JQ_CAMP = [[1,2],[3,2],[2,3],[1,4],[3,4],[1,7],[3,7],[2,8],[1,9],[3,9]];
const JQ_HQ = [[1,0],[3,0],[1,11],[3,11]];

function drawJunqiBoard(pad, cell, cols, rows, W, H) {
  wood(W, H);
  const at = (x, y) => [pad + x * cell, pad + y * cell];
  const isCamp = (x, y) => JQ_CAMP.some(([a, b]) => a === x && b === y);
  const railRow = (y) => [1, 5, 6, 10].includes(y);
  const railCol = (x) => x === 0 || x === 4;

  // 连线
  for (let y = 0; y < rows; y++) {
    for (let x = 0; x < cols; x++) {
      for (const [dx, dy] of [[1, 0], [0, 1]]) {
        const nx = x + dx, ny = y + dy;
        if (nx >= cols || ny >= rows) continue;
        const rail = (dx === 1 && railRow(y)) || (dy === 1 && railCol(x));
        ctx.beginPath();
        ctx.moveTo(...at(x, y));
        ctx.lineTo(...at(nx, ny));
        ctx.strokeStyle = rail ? 'rgba(70,44,20,.95)' : 'rgba(70,44,20,.45)';
        ctx.lineWidth = rail ? 5 : 1.4;
        ctx.stroke();
      }
    }
  }

  // 行营
  for (const [x, y] of JQ_CAMP) {
    const [cx, cy] = at(x, y);
    const r = cell * 0.34;
    ctx.beginPath();
    ctx.arc(cx, cy, r, 0, Math.PI * 2);
    ctx.fillStyle = 'rgba(255,246,225,.55)';
    ctx.fill();
    ctx.strokeStyle = 'rgba(70,44,20,.75)';
    ctx.lineWidth = 1.6;
    ctx.stroke();
  }

  // 大本营
  for (const [x, y] of JQ_HQ) {
    const [cx, cy] = at(x, y);
    const s = cell * 0.42;
    ctx.strokeStyle = 'rgba(70,44,20,.8)';
    ctx.lineWidth = 1.8;
    ctx.strokeRect(cx - s, cy - s, s * 2, s * 2);
    ctx.strokeRect(cx - s - 4, cy - s - 4, s * 2 + 8, s * 2 + 8);
  }
}

function drawJqPiece(cx, cy, cell, v) {
  const side = v > 0 ? 1 : 2;
  const t = Math.abs(v);
  const unknown = t === 88;
  const name = unknown ? '?' : (JQ_NAME[t] || '?');
  const w = cell * 0.8, h = cell * 0.46;

  ctx.save();
  ctx.beginPath();
  ctx.roundRect(cx - w / 2, cy - h / 2 + 2, w, h, 5);
  ctx.fillStyle = 'rgba(0,0,0,.28)';
  ctx.fill();

  if (unknown) {
    // 没看破的敌方棋子：盖着的牌
    const g = ctx.createLinearGradient(cx, cy - h / 2, cx, cy + h / 2);
    g.addColorStop(0, '#5b6b7c');
    g.addColorStop(1, '#33404d');
    ctx.beginPath();
    ctx.roundRect(cx - w / 2, cy - h / 2, w, h, 5);
    ctx.fillStyle = g;
    ctx.fill();
    ctx.lineWidth = 1;
    ctx.strokeStyle = 'rgba(0,0,0,.55)';
    ctx.stroke();
    ctx.fillStyle = '#dfe8f2';
    ctx.font = `600 ${Math.round(cell * 0.3)}px "Microsoft YaHei",sans-serif`;
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText('？', cx, cy + 0.5);
    ctx.restore();
    return;
  }

  const g = ctx.createLinearGradient(cx, cy - h / 2, cx, cy + h / 2);
  if (side === 1) {
    g.addColorStop(0, '#fff6e2');
    g.addColorStop(1, '#e2c99b');
  } else {
    g.addColorStop(0, '#4a4a4c');
    g.addColorStop(1, '#232325');
  }
  ctx.beginPath();
  ctx.roundRect(cx - w / 2, cy - h / 2, w, h, 5);
  ctx.fillStyle = g;
  ctx.fill();
  ctx.lineWidth = 1;
  ctx.strokeStyle = side === 1 ? 'rgba(120,80,40,.6)' : 'rgba(0,0,0,.6)';
  ctx.stroke();

  ctx.fillStyle = side === 1 ? '#a8261c' : '#f0e6d2';
  ctx.font = `600 ${Math.round(cell * 0.26)}px "Microsoft YaHei",sans-serif`;
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.fillText(name, cx, cy + 0.5);
  ctx.restore();
}

function stone(cx, cy, r, v) {
  ctx.save();
  ctx.beginPath();
  ctx.arc(cx, cy + 1.5, r, 0, Math.PI * 2);
  ctx.fillStyle = 'rgba(0,0,0,.28)';
  ctx.fill();

  const g = ctx.createRadialGradient(cx - r * .35, cy - r * .4, r * .1, cx, cy, r * 1.05);
  if (v === 1) {
    g.addColorStop(0, '#6d6a67');
    g.addColorStop(.45, '#26241f');
    g.addColorStop(1, '#0b0a09');
  } else {
    g.addColorStop(0, '#ffffff');
    g.addColorStop(.55, '#efe8dd');
    g.addColorStop(1, '#c9bda9');
  }
  ctx.beginPath();
  ctx.arc(cx, cy, r, 0, Math.PI * 2);
  ctx.fillStyle = g;
  ctx.fill();
  ctx.lineWidth = .8;
  ctx.strokeStyle = v === 1 ? 'rgba(255,255,255,.12)' : 'rgba(120,100,70,.35)';
  ctx.stroke();
  ctx.restore();
}

function drawXqPiece(cx, cy, cell, v) {
  const side = v > 0 ? 1 : 2;
  const t = Math.abs(v);
  const ch = (PIECE_CHAR[t] || ['?', '?'])[side - 1];
  const r = cell * 0.42;

  ctx.save();
  ctx.beginPath();
  ctx.arc(cx, cy + 2, r, 0, Math.PI * 2);
  ctx.fillStyle = 'rgba(0,0,0,.3)';
  ctx.fill();

  const g = ctx.createRadialGradient(cx - r * .35, cy - r * .45, r * .1, cx, cy, r * 1.05);
  g.addColorStop(0, '#fff8e6');
  g.addColorStop(.6, '#efdcb8');
  g.addColorStop(1, '#cfae7c');
  ctx.beginPath();
  ctx.arc(cx, cy, r, 0, Math.PI * 2);
  ctx.fillStyle = g;
  ctx.fill();
  ctx.lineWidth = 1.2;
  ctx.strokeStyle = 'rgba(90,60,30,.55)';
  ctx.stroke();

  ctx.fillStyle = side === 1 ? '#a8261c' : '#1d1a17';
  ctx.font = `${Math.round(cell * 0.52)}px "KaiTi","STKaiti","Microsoft YaHei",serif`;
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.fillText(ch, cx, cy + 1);
  ctx.restore();
}

/* ---------- 交互 ---------- */
function isOver() { return state.data && state.data.over; }

function pick(ev) {
  const d = state.data;
  if (!d) return null;
  const { cols, rows, pad, cell } = geom();
  const rect = canvas.getBoundingClientRect();
  const sx = (ev.clientX - rect.left) * (canvas.width / rect.width);
  const sy = (ev.clientY - rect.top) * (canvas.height / rect.height);
  const x = Math.round((sx - pad) / cell);
  const y = Math.round((sy - pad) / cell);
  if (x < 0 || y < 0 || x >= cols || y >= rows) return null;
  if (Math.hypot(sx - (pad + x * cell), sy - (pad + y * cell)) > cell * .55) return null;
  return [x, y];
}

canvas.addEventListener('mousemove', (ev) => {
  if (state.game !== 'gomoku' && state.game !== 'go') return;
  state.hover = pick(ev);
  draw();
});
canvas.addEventListener('mouseleave', () => { state.hover = null; draw(); });

canvas.addEventListener('click', async (ev) => {
  if (state.busy || isOver()) return;
  if (state.data && state.data.auto) return;   // 两个 AI 在下的局，人不许插手
  const p = pick(ev);
  if (!p) return;
  if (state.game === 'xiangqi' || state.game === 'junqi') return onPointClick(p);
  return playHuman({ x: p[0], y: p[1] });
});

async function onPointClick([x, y]) {
  const d = state.data;
  const mine = d.to_play === 1;
  const v = d.board[y][x];

  // 已选中且有合法目标 -> 走
  if (state.sel) {
    const hit = state.legal.find((m) =>
      m[0] === state.sel[0] && m[1] === state.sel[1] && m[2] === x && m[3] === y);
    if (hit) {
      state.sel = null;
      return playHuman({ move: hit });
    }
  }
  // 选自己的子
  if (!mine) { flash('现在轮到 AI 走'); return; }
  if (!v || (v > 0) !== mine) { state.sel = null; draw(); return; }
  state.sel = [x, y];
  state.legal = await fetchLegal();
  draw();
}

async function fetchLegal() {
  try {
    const r = await API(`/api/legal?id=${state.id}`);
    state.legal = r.moves || [];
  } catch { state.legal = []; }
  return state.legal;
}

async function playHuman(payload) {
  try {
    state.busy = true;
    canvas.classList.add('locked');
    state.data = await API('/api/move', { id: state.id, ...payload });
    state.sel = null;
    render();
    if (!isOver() && state.data.autoplay !== false) await playAI();
  } catch (e) {
    flash(e.message);
  } finally {
    state.busy = false;
    canvas.classList.remove('locked');
    render();
  }
}

async function playAI() {
  $('thinking').hidden = false;
  try {
    const t0 = performance.now();
    const d = await API('/api/ai', { id: state.id });
    state.lastThink = Math.max(0, performance.now() - t0);
    state.data = d;
  } finally {
    $('thinking').hidden = true;
  }
}

/* ---------- 渲染文字 ---------- */
function render() {
  draw();
  const d = state.data;
  if (!d) return;
  const named = d.game === 'xiangqi' || d.game === 'junqi';
  const sideName = (s) => (named ? (s === 1 ? '红' : '黑') : (s === 1 ? '黑' : '白'));
  const auto = !!d.auto;
  const who1 = auto ? 'AI 甲' : '你';
  const who2 = auto ? 'AI 乙' : 'AI';
  const me = d.to_play === 1 ? who1 : who2;

  if (d.winner === 0) $('status').textContent = '和棋。';
  else if (d.winner === 1) $('status').textContent = auto ? 'AI 甲赢了。' : '你赢了。';
  else if (d.winner === 2) $('status').textContent = auto ? 'AI 乙赢了。' : 'AI 赢了。';
  else {
    const chk = d.game === 'xiangqi' && d.in_check ? ' · 将军！' : '';
    $('status').textContent = `轮到${me}（${sideName(d.to_play)}）${chk}`;
  }

  const moves = d.game === 'gomoku' ? Math.ceil(d.history.length / 2) : d.history.length;
  const avg = ((d.ai_avg_ms || 0) / 1000).toFixed(2);
  const pace = d.pace_ms ? ` · 落子前停 ${(d.pace_ms / 1000).toFixed(0)}s` : '';
  if (d.game === 'go') {
    const cap = d.captured || { 1: 0, 2: 0 };
    $('meta').textContent = `第 ${moves} 手 · 提子 ${who1} ${cap[1]} / ${who2} ${cap[2]} · 上一手想了 ${(state.lastThink / 1000).toFixed(1)}s${pace}`;
    if (d.score) {
      const [b, w] = d.score;
      $('status').textContent = `终局：黑 ${b.toFixed(1)} · 白 ${w.toFixed(1)}（贴 ${d.komi}）`;
    }
  } else {
    $('meta').textContent = `第 ${moves} 手 · 上一手想了 ${(state.lastThink / 1000).toFixed(1)}s · 平均 ${avg}s${pace}`;
  }
  // 双 AI 局的档位是固定的（先手标准、后手休闲），不显示手动的档位选择
  $('styleRow').hidden = auto || !hasStyle(d.game);
  $('passBtn').hidden = d.game !== 'go';
  $('pauseBtn').hidden = !auto;
  $('pauseBtn').textContent = state.paused ? '继续' : '暂停';
  $('undoBtn').hidden = auto;
  $('undoBtn').disabled = d.history.length === 0 || state.busy;
  $('thinkOut').textContent = (d.think_ms / 1000).toFixed(1) + ' 秒';
  $('think').value = d.think_ms;
  $('style').value = d.style || 'normal';
  $('sub').textContent =
    auto ? `AI 甲 vs AI 乙 · 你只看 · 想 ${(d.think_ms / 1000).toFixed(1)} 秒 + 停 ${(d.pace_ms / 1000).toFixed(0)} 秒` :
    d.game === 'xiangqi' ? '你执红先手 · AI 执黑' :
    d.game === 'junqi' ? `你执红（下方）· AI 执黑（上方）· ${d.hidden ? '暗棋' : '明棋'}` :
    d.game === 'go' ? `你执黑先手 · AI 执白 · ${d.width} 路 · 贴 ${d.komi} 目` :
    '你执黑先手 · AI 执白';
  syncQuick();
  scheduleAuto();
}

let flashTimer = null;
function flash(msg) {
  $('status').textContent = '⚠ ' + msg;
  clearTimeout(flashTimer);
  flashTimer = setTimeout(render, 2600);
}

/* ---------- 两个 AI 自己下 ---------- */
let autoTimer = null;

function hasStyle(game) {
  return game === 'gomoku' || game === 'xiangqi' || game === 'go';
}

function scheduleAuto() {
  clearTimeout(autoTimer);
  const d = state.data;
  if (!d || !d.auto || state.paused || state.busy || isOver()) return;
  autoTimer = setTimeout(runStep, 400);
}

async function runStep() {
  const d = state.data;
  if (!d || !d.auto || state.paused || state.busy || isOver()) return;
  state.busy = true;
  canvas.classList.add('locked');
  $('thinking').hidden = false;
  $('thinking').querySelector('em').textContent =
    d.to_play === 1 ? 'AI 甲正在思考……' : 'AI 乙正在思考……';
  try {
    state.data = await API('/api/step', { id: state.id });
    state.lastThink = state.data.elapsed_ms || 0;
  } catch (e) {
    flash(e.message);
  } finally {
    state.busy = false;
    canvas.classList.remove('locked');
    $('thinking').hidden = true;
    render();
  }
}

/* 别的地方（插件、另一个浏览器标签页）落了子，这里也要跟着动 */
setInterval(async () => {
  if (!state.id || state.busy) return;
  try {
    const d = await API(`/api/state?id=${state.id}`);
    const before = state.data ? state.data.history.length : -1;
    if (d.history.length !== before) {
      state.data = d;
      state.sel = null;
      render();
    }
  } catch { /* 服务没起来就算了 */ }
}, 1200);

/* ---------- 控制 ---------- */
async function newGame() {
  state.busy = true;
  try {
    const think = Number($('think').value);
    const body = { game: $('game').value, think_ms: think, style: $('style').value };
    const isGo = body.game === 'go';
    const isJq = body.game === 'junqi';
    $('size').hidden = !isGo;
    $('hiddenRow').hidden = !isJq;
    $('styleRow').hidden = !hasStyle(body.game);
    if (isGo) body.size = Number($('size').value);
    if (isJq) body.hidden = $('hidden').checked;
    if (state.autoWanted) {
      body.auto = true;
      body.style1 = 'normal';    // 先手（AI 甲）：标准档
      body.style2 = 'casual';    // 后手（AI 乙）：休闲档
      state.paused = false;
    }
    state.data = await API('/api/new', body);
    state.id = state.data.id;
    state.game = state.data.game;
    state.sel = null;
    state.legal = [];
    state.lastThink = 0;
    if (state.game === 'xiangqi' || state.game === 'junqi') await fetchLegal();
    render();
  } catch (e) {
    flash(e.message);
  } finally {
    state.busy = false;
  }
}

$('game').onchange = () => {
  $('size').hidden = $('game').value !== 'go';
  $('hiddenRow').hidden = $('game').value !== 'junqi';
  $('styleRow').hidden = !hasStyle($('game').value);
};

$('newBtn').onclick = newGame;

$('think').oninput = () => {
  const ms = Number($('think').value);
  $('thinkOut').textContent = (ms / 1000).toFixed(1) + ' 秒';
};
$('think').onchange = async () => {
  if (!state.id) return;
  state.data = await API('/api/config', { id: state.id, think_ms: Number($('think').value) });
  render();
};

$('style').onchange = async () => {
  if (!state.id) return;
  state.data = await API('/api/config', { id: state.id, style: $('style').value });
  render();
};

$('undoBtn').onclick = async () => {
  if (!state.id) return;
  try {
    state.data = await API('/api/undo', { id: state.id, steps: 2 });
    state.sel = null;
    if (state.game !== 'gomoku') await fetchLegal();
    render();
  } catch (e) { flash(e.message); }
};

$('passBtn').onclick = async () => {
  if (!state.id) return;
  try {
    state.busy = true;
    state.data = await API('/api/move', { id: state.id, pass: true });
    render();
    if (!isOver() && state.data.autoplay !== false) await playAI();
  } catch (e) {
    flash(e.message);
  } finally {
    state.busy = false;
    render();
  }
};

$('resignBtn').onclick = async () => {
  if (!state.id) return;
  try {
    state.data = await API('/api/resign', { id: state.id, player: 1 });
    render();
  } catch (e) { flash(e.message); }
};

/* ---------- 快捷入口 ---------- */
function syncQuick() {
  const g = $('game').value;
  const h = g === 'junqi' && $('hidden').checked;
  const auto = !!(state.data && state.data.auto);
  document.querySelectorAll('#quick .chip[data-game]').forEach((b) => {
    const same = b.dataset.game === g;
    const wantHidden = b.dataset.hidden === '1';
    const wantAuto = b.dataset.auto === '1';
    b.classList.toggle('active', same && wantHidden === h && wantAuto === auto);
  });
}

async function pickGame(game, hidden, auto) {
  $('game').value = game;
  $('hidden').checked = !!hidden;
  state.autoWanted = !!auto;
  $('size').hidden = game !== 'go';
  $('hiddenRow').hidden = game !== 'junqi';
  $('styleRow').hidden = !hasStyle(game);
  await newGame();
}

$('quick').addEventListener('click', (e) => {
  const b = e.target.closest('.chip[data-game]');
  if (!b) return;
  pickGame(b.dataset.game, b.dataset.hidden === '1', b.dataset.auto === '1');
});

$('pauseBtn').onclick = () => {
  state.paused = !state.paused;
  render();
};

$('againBtn').onclick = () => newGame();

async function boot() {
  const cat = await API('/api/catalog');
  const sel = $('game');
  sel.innerHTML = cat.games.map((g) =>
    `<option value="${g.key}">${g.title}${g.ready ? '' : '（还没做）'}</option>`).join('');
  const q = new URLSearchParams(location.search);
  const want = q.get('game');
  if (want && cat.games.some((g) => g.key === want)) sel.value = want;
  if (q.get('hidden') === '1') $('hidden').checked = true;
  $('size').hidden = sel.value !== 'go';
  $('hiddenRow').hidden = sel.value !== 'junqi';
  $('styleRow').hidden = !hasStyle(sel.value);

  // 没指定棋种时，先接上最近那盘（可能是插件开的），别一刷新就给冲掉
  if (!want) {
    try {
      const latest = await API('/api/latest');
      if (latest && latest.id && !latest.error) {
        state.data = latest;
        state.id = latest.id;
        state.game = latest.game;
        state.autoWanted = !!latest.auto;
        sel.value = latest.game;
        $('think').value = latest.think_ms;
        if (latest.game === 'go' && latest.width) $('size').value = String(latest.width);
        if (latest.hidden) $('hidden').checked = true;
        if (latest.game === 'xiangqi' || latest.game === 'junqi') await fetchLegal();
        render();
        return;
      }
    } catch (e) { /* 没有就新开一盘 */ }
  }
  await newGame();
}

boot();
