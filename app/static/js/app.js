const $ = id => document.getElementById(id);

const ALERTS_PER_PAGE = 10;
let allAlerts = [];
let currentAlertPage = 1;

async function api(url, opts = {}) {
  const r = await fetch(url, { headers: { 'Content-Type': 'application/json' }, ...opts });
  const d = await r.json();
  if (!r.ok) throw Error(d.error || 'Request failed');
  return d;
}

function esc(s) {
  return String(s ?? '').replace(/[&<>"']/g, c => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
  }[c]));
}

function renderAlertPage() {
  const totalItems = allAlerts.length;
  const totalPages = Math.max(1, Math.ceil(totalItems / ALERTS_PER_PAGE));
  if (currentAlertPage > totalPages) currentAlertPage = totalPages;
  if (currentAlertPage < 1) currentAlertPage = 1;

  const startIdx = (currentAlertPage - 1) * ALERTS_PER_PAGE;
  const endIdx = Math.min(startIdx + ALERTS_PER_PAGE, totalItems);
  const pageItems = allAlerts.slice(startIdx, endIdx);

  $('alert-rows').innerHTML = pageItems.map((x, idx) => {
    const globalNo = startIdx + idx + 1;
    return `
      <tr>
        <td>#${globalNo}</td>
        <td>${esc(x.created_at)}</td>
        <td>${esc(x.source_ip)}</td>
        <td>${esc(x.type)}</td>
        <td><span class="sev-tag">${esc(x.severity)}</span></td>
        <td>${esc(x.message)}</td>
        <td>${esc(x.action)}</td>
        <td><button type="button" class="btn-ui btn-ui--danger btn-ui--xs" onclick="deleteAlert(${Number(x.id)})">Delete</button></td>
      </tr>
    `;
  }).join('') || '<tr><td colspan="8">No alerts</td></tr>';

  $('alert-page-badge').textContent = `HALAMAN ${currentAlertPage}/${totalPages} · 10/HAL`;
  $('alert-pager-info').textContent = totalItems === 0
    ? 'Tidak ada alert tercatat · 10 alert per halaman'
    : `Menampilkan ${startIdx + 1}–${endIdx} dari ${totalItems} alert (Halaman ${currentAlertPage} dari ${totalPages})`;

  const btns = [];
  btns.push(`<button type="button" class="page-num-btn" ${currentAlertPage <= 1 ? 'disabled' : ''} onclick="goAlertPage(${currentAlertPage - 1})">Prev</button>`);
  for (let p = 1; p <= totalPages; p++) {
    btns.push(`<button type="button" class="page-num-btn ${p === currentAlertPage ? 'is-current' : ''}" onclick="goAlertPage(${p})">Hal ${p}</button>`);
  }
  btns.push(`<button type="button" class="page-num-btn" ${currentAlertPage >= totalPages ? 'disabled' : ''} onclick="goAlertPage(${currentAlertPage + 1})">Next</button>`);
  $('alert-pager-buttons').innerHTML = btns.join('');
}

function goAlertPage(page) {
  currentAlertPage = page;
  renderAlertPage();
}

async function refresh() {
  try {
    const s = await api('/api/overview');
    $('failed').textContent = s.failed_logins;
    $('attacks').textContent = s.detected_attacks;
    $('suspicious').textContent = s.suspicious_ips;
    $('blocked-count').textContent = s.blocked_ips;
    $('active-alerts').textContent = s.active_alerts;

    const a = await api('/api/alerts');
    allAlerts = Array.isArray(a) ? a : [];
    renderAlertPage();

    const b = await api('/api/blocked');
    $('blocked-rows').innerHTML = b.map(x => `
      <tr>
        <td>${esc(x.ip)}</td>
        <td>${esc(x.detection_type)}</td>
        <td>${x.failed_attempts}</td>
        <td>${esc(x.reason)}</td>
        <td>${esc(x.blocked_at)}</td>
        <td>${esc(x.source)}</td>
        <td><button type="button" class="btn-ui btn-ui--warn btn-ui--xs" onclick="unblock('${esc(x.ip)}')">Unblock</button></td>
      </tr>
    `).join('') || '<tr><td colspan="7">No blocked IPs</td></tr>';

    const st = await api('/api/simulate/status');
    $('sim-status').textContent = `${st.message} · generated ${st.generated || 0} · ${st.ip || ''}`;
  } catch (e) {
    console.error(e);
  }
}

async function startSim() {
  try {
    const d = await api('/api/simulate/start', {
      method: 'POST',
      body: JSON.stringify({
        ip: $('sim-ip').value,
        mode: $('sim-mode').value,
        attempts: $('sim-count').value,
        interval: $('sim-interval').value
      })
    });
    $('sim-status').textContent = JSON.stringify(d);
    await refresh();
    await charts();
  } catch (e) {
    alert(e.message);
  }
}

async function stopSim() {
  await api('/api/simulate/stop', { method: 'POST' });
  await refresh();
  await charts();
}

async function manualBlock() {
  if (!confirm(`Block ${$('block-ip').value}?`)) return;
  try {
    await api('/api/block', {
      method: 'POST',
      body: JSON.stringify({
        ip: $('block-ip').value,
        reason: $('block-reason').value || 'Manual block from dashboard'
      })
    });
    await refresh();
  } catch (e) {
    alert(e.message);
  }
}

async function unblock(ip) {
  if (!confirm(`Unblock ${ip}?`)) return;
  try {
    await api('/api/unblock', { method: 'POST', body: JSON.stringify({ ip }) });
    await refresh();
  } catch (e) {
    alert(e.message);
  }
}

async function verifyAccess() {
  const ip = $('verify-ip').value;
  try {
    const r = await fetch('/protected?test_ip=' + encodeURIComponent(ip));
    const d = await r.json();
    $('verify-result').textContent = `HTTP ${r.status}
${JSON.stringify(d, null, 2)}`;
  } catch (e) {
    $('verify-result').textContent = e.message;
  }
}

async function loadLogs() {
  const p = new URLSearchParams({
    ip: $('filter-ip').value,
    type: $('filter-type').value,
    q: $('filter-q').value
  });
  const rows = await api('/api/logs?' + p);
  $('log-rows').innerHTML = rows.map(x => `
    <tr>
      <td>${esc(x.timestamp)}</td>
      <td>${esc(x.event_type)}</td>
      <td>${esc(x.source_ip)}</td>
      <td>${esc(x.username)}</td>
      <td>${esc(x.message)}</td>
    </tr>
  `).join('');
}

async function saveSettings() {
  try {
    await api('/api/settings', {
      method: 'POST',
      body: JSON.stringify({
        threshold: $('threshold').value,
        window_seconds: $('window').value,
        block_seconds: $('block-seconds').value
      })
    });
    showPolicySummary();
    alert('Settings saved');
  } catch (e) {
    alert(e.message);
  }
}

function prepCanvas(canvas) {
  const wrap = canvas.parentElement;
  const w = Math.max(260, (wrap && wrap.clientWidth) || canvas.clientWidth || 420);
  const h = Math.max(180, (wrap && wrap.clientHeight) || canvas.clientHeight || 215);
  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  canvas.width = Math.floor(w * dpr);
  canvas.height = Math.floor(h * dpr);
  const ctx = canvas.getContext('2d');
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  return { ctx, w, h };
}

function drawNativeTrend(canvas, labels, values, labelText) {
  const { ctx, w, h } = prepCanvas(canvas);
  ctx.clearRect(0, 0, w, h);

  const padL = 40, padR = 16, padT = 24, padB = 34;
  const plotW = Math.max(40, w - padL - padR);
  const plotH = Math.max(40, h - padT - padB);
  const maxVal = Math.max(5, ...values.map(v => Number(v) || 0));

  // Legend
  ctx.fillStyle = '#57a396';
  ctx.fillRect(padL, 8, 12, 3);
  ctx.fillStyle = '#9aa4b2';
  ctx.font = '11px monospace';
  ctx.textAlign = 'left';
  ctx.fillText(labelText, padL + 18, 13);

  // Horizontal grid & Y labels
  const steps = 4;
  ctx.font = '10px monospace';
  for (let i = 0; i <= steps; i++) {
    const frac = i / steps;
    const y = padT + plotH - frac * plotH;
    const tickVal = Math.round(frac * maxVal);
    ctx.strokeStyle = '#272c36';
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.moveTo(padL, y);
    ctx.lineTo(padL + plotW, y);
    ctx.stroke();

    ctx.fillStyle = '#788290';
    ctx.textAlign = 'right';
    ctx.fillText(String(tickVal), padL - 7, y + 3);
  }

  const count = values.length;
  const pts = values.map((val, idx) => {
    const x = count === 1
      ? padL + plotW / 2
      : padL + (idx / (count - 1)) * plotW;
    const y = padT + plotH - ((Number(val) || 0) / maxVal) * plotH;
    return { x, y, val: Number(val) || 0, lbl: String(labels[idx] ?? '') };
  });

  // Area fill
  if (pts.length >= 2) {
    ctx.beginPath();
    ctx.moveTo(pts[0].x, padT + plotH);
    pts.forEach(p => ctx.lineTo(p.x, p.y));
    ctx.lineTo(pts[pts.length - 1].x, padT + plotH);
    ctx.closePath();
    ctx.fillStyle = 'rgba(87, 163, 150, 0.16)';
    ctx.fill();
  }

  // Line
  if (pts.length >= 2) {
    ctx.beginPath();
    pts.forEach((p, i) => (i === 0 ? ctx.moveTo(p.x, p.y) : ctx.lineTo(p.x, p.y)));
    ctx.strokeStyle = '#57a396';
    ctx.lineWidth = 2;
    ctx.stroke();
  }

  // Points & X labels
  ctx.textAlign = 'center';
  pts.forEach((p, idx) => {
    ctx.beginPath();
    ctx.arc(p.x, p.y, 4, 0, Math.PI * 2);
    ctx.fillStyle = '#57a396';
    ctx.fill();
    ctx.strokeStyle = '#171a1f';
    ctx.lineWidth = 1.5;
    ctx.stroke();

    if (p.val > 0) {
      ctx.fillStyle = '#d4dae2';
      ctx.font = '10px monospace';
      ctx.fillText(String(p.val), p.x, Math.max(padT + 10, p.y - 8));
    }

    const showLabel = count <= 8 || idx % Math.ceil(count / 6) === 0 || idx === count - 1;
    if (showLabel) {
      ctx.fillStyle = '#788290';
      ctx.font = '10px monospace';
      ctx.fillText(p.lbl.slice(-8), p.x, h - 10);
    }
  });
}

function drawNativeBar(canvas, labels, values, labelText) {
  const { ctx, w, h } = prepCanvas(canvas);
  ctx.clearRect(0, 0, w, h);

  const padL = 108, padR = 24, padT = 24, padB = 26;
  const plotW = Math.max(40, w - padL - padR);
  const plotH = Math.max(40, h - padT - padB);
  const maxVal = Math.max(5, ...values.map(v => Number(v) || 0));

  // Legend
  ctx.fillStyle = 'rgba(199, 146, 72, 0.75)';
  ctx.fillRect(padL, 8, 12, 10);
  ctx.fillStyle = '#9aa4b2';
  ctx.font = '11px monospace';
  ctx.textAlign = 'left';
  ctx.fillText(labelText, padL + 18, 17);

  // Vertical grid & X labels
  const steps = 4;
  ctx.font = '10px monospace';
  ctx.textAlign = 'center';
  for (let i = 0; i <= steps; i++) {
    const frac = i / steps;
    const x = padL + frac * plotW;
    const tickVal = Math.round(frac * maxVal);
    ctx.strokeStyle = '#272c36';
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.moveTo(x, padT);
    ctx.lineTo(x, padT + plotH);
    ctx.stroke();

    ctx.fillStyle = '#788290';
    ctx.fillText(String(tickVal), x, h - 8);
  }

  const rows = Math.max(1, values.length);
  const slotH = plotH / rows;
  const barH = Math.min(24, Math.max(10, slotH * 0.58));

  values.forEach((val, idx) => {
    const num = Number(val) || 0;
    const yCenter = padT + idx * slotH + slotH / 2;
    const yTop = yCenter - barH / 2;
    const barW = Math.max(2, (num / maxVal) * plotW);

    ctx.fillStyle = '#9aa4b2';
    ctx.font = '10.5px monospace';
    ctx.textAlign = 'right';
    ctx.fillText(String(labels[idx] ?? 'IP'), padL - 8, yCenter + 4);

    ctx.fillStyle = 'rgba(199, 146, 72, 0.72)';
    ctx.strokeStyle = '#c79248';
    ctx.lineWidth = 1;
    ctx.fillRect(padL, yTop, barW, barH);
    ctx.strokeRect(padL, yTop, barW, barH);

    ctx.fillStyle = '#d4dae2';
    ctx.font = '10px monospace';
    ctx.textAlign = 'left';
    ctx.fillText(String(num), padL + barW + 6, yCenter + 4);
  });
}

let trendChart, ipChart;

async function charts() {
  try {
    const d = await api('/api/analytics');

    const rawTrend = Array.isArray(d.failed_by_hour) ? d.failed_by_hour : [];
    const trendLabels = rawTrend.length ? rawTrend.map(x => x.hour) : ['No Data'];
    const trendValues = rawTrend.length ? rawTrend.map(x => Number(x.count) || 0) : [0];

    const rawIps = Array.isArray(d.top_ips) ? d.top_ips : [];
    const ipLabels = rawIps.length ? rawIps.map(x => x.ip) : ['No Data'];
    const ipValues = rawIps.length ? rawIps.map(x => Number(x.count) || 0) : [0];

    if (typeof window.Chart === 'function') {
      const ctx = $('trend').getContext('2d');
      if (trendChart) {
        trendChart.destroy();
        trendChart = null;
      }
      trendChart = new window.Chart(ctx, {
        type: 'line',
        data: {
          labels: trendLabels,
          datasets: [{
            label: 'Failed logins',
            data: trendValues,
            borderColor: '#57a396',
            backgroundColor: 'rgba(87, 163, 150, 0.16)',
            borderWidth: 2,
            pointRadius: 3.5,
            pointHoverRadius: 5,
            pointBackgroundColor: '#57a396',
            pointBorderColor: '#171a1f',
            pointBorderWidth: 1.5,
            fill: true,
            tension: 0.25
          }]
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          animation: false,
          interaction: { mode: 'index', intersect: false },
          plugins: {
            legend: {
              labels: { color: '#9aa4b2', font: { family: 'JetBrains Mono', size: 10.5 } }
            },
            tooltip: {
              backgroundColor: '#13161a',
              titleColor: '#d4dae2',
              bodyColor: '#57a396',
              borderColor: '#323946',
              borderWidth: 1
            }
          },
          scales: {
            x: {
              ticks: { color: '#788290', font: { family: 'JetBrains Mono', size: 10 }, maxRotation: 25 },
              grid: { color: '#272c36' }
            },
            y: {
              beginAtZero: true,
              suggestedMax: 5,
              ticks: { color: '#788290', font: { family: 'JetBrains Mono', size: 10 }, precision: 0 },
              grid: { color: '#272c36' }
            }
          }
        }
      });

      const c = $('topips').getContext('2d');
      if (ipChart) {
        ipChart.destroy();
        ipChart = null;
      }
      ipChart = new window.Chart(c, {
        type: 'bar',
        data: {
          labels: ipLabels,
          datasets: [{
            label: 'Attempts',
            data: ipValues,
            backgroundColor: 'rgba(199, 146, 72, 0.72)',
            borderColor: '#c79248',
            borderWidth: 1,
            borderRadius: 3,
            maxBarThickness: 28
          }]
        },
        options: {
          indexAxis: 'y',
          responsive: true,
          maintainAspectRatio: false,
          animation: false,
          plugins: {
            legend: {
              labels: { color: '#9aa4b2', font: { family: 'JetBrains Mono', size: 10.5 } }
            },
            tooltip: {
              backgroundColor: '#13161a',
              titleColor: '#d4dae2',
              bodyColor: '#c79248',
              borderColor: '#323946',
              borderWidth: 1
            }
          },
          scales: {
            x: {
              beginAtZero: true,
              suggestedMax: 5,
              ticks: { color: '#788290', font: { family: 'JetBrains Mono', size: 10 }, precision: 0 },
              grid: { color: '#272c36' }
            },
            y: {
              ticks: { color: '#9aa4b2', font: { family: 'JetBrains Mono', size: 10.5 } },
              grid: { color: '#272c36' }
            }
          }
        }
      });
    } else {
      drawNativeTrend($('trend'), trendLabels, trendValues, 'Failed logins');
      drawNativeBar($('topips'), ipLabels, ipValues, 'Attempts');
    }
  } catch (e) {
    console.error('Chart render error:', e);
    drawNativeTrend($('trend'), ['No Data'], [0], 'Failed logins');
    drawNativeBar($('topips'), ['No Data'], [0], 'Attempts');
  }
}

window.addEventListener('resize', () => {
  if (!window.Chart) {
    charts();
  }
});

function showPolicySummary() {
  const t = $('threshold').value, w = $('window').value, b = $('block-seconds').value;
  $('policy-summary').textContent = `Setelah ${t} kegagalan dalam ${w} detik, IP diblokir selama ${b} detik lalu dibuka otomatis.`;
}

api('/api/settings').then(s => {
  $('threshold').value = s.threshold;
  $('window').value = s.window_seconds;
  $('block-seconds').value = s.block_seconds;
  showPolicySummary();
}).catch(() => {});

refresh();
loadLogs();
charts();
setInterval(refresh, 3000);
setInterval(() => {
  loadLogs();
  charts();
}, 10000);

async function deleteAlert(id) {
  if (!confirm(`Hapus alert #${id} dari Live Alert Feed? Security Logs tidak akan dihapus.`)) return;
  try {
    await api(`/api/alerts/${id}`, { method: 'DELETE' });
    await refresh();
  } catch (e) {
    alert(e.message);
  }
}

async function clearAlerts() {
  if (!confirm('Hapus SEMUA alert dari Live Alert Feed? Security Logs, percobaan login, dan riwayat blokir tetap tersimpan.')) return;
  try {
    const result = await api('/api/alerts', { method: 'DELETE' });
    currentAlertPage = 1;
    await refresh();
    alert(`${result.deleted} alert dihapus. Security Logs tetap tersimpan.`);
  } catch (e) {
    alert(e.message);
  }
}
