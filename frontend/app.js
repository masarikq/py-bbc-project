let map, markers = [];
let mode = 'login';
const fallbackImages = {
  'Активный отдых': 'https://images.unsplash.com/photo-1551632811-561732d1e306?w=1200',
  'Релакс и отдых': 'https://images.unsplash.com/photo-1540555700478-4be289fbecef?w=1200',
  'Экскурсии': 'https://images.unsplash.com/photo-1564399579883-451a5d44ec08?w=1200',
  'Достопримечательности': 'https://images.unsplash.com/photo-1523731407965-2430cd12f5e4?w=1200',
  'Природа': 'https://images.unsplash.com/photo-1500534623283-312aade485b7?w=1200',
  'Развлечения': 'https://images.unsplash.com/photo-1513883049090-d0b7439799bf?w=1200'
};
const api = (url, opts = {}) => fetch('/api' + url, {headers: {'Content-Type': 'application/json'}, ...opts}).then(async r => { const d = await r.json(); if (!r.ok) throw Error(d.detail || 'Ошибка'); return d; });
function imageFor(x) { return x.image_url || fallbackImages[x.category] || fallbackImages['Природа']; }
function card(x) { return `<article class="card" onclick="location.href='/tour/${x.id}'"><img src="${imageFor(x)}" onerror="this.src='${fallbackImages[x.category] || fallbackImages['Природа']}'"><div class="card-body"><h3>${x.name}</h3><div class="meta">${x.city} · ${x.category} · ${x.duration} ч</div><div class="price">${x.price.toLocaleString('ru-RU')} ₽ <small> · ★ ${x.rating}</small></div><div class="card-actions"><button onclick="event.stopPropagation(); location.href='/tour/${x.id}#booking'">Забронировать</button><button class="outline" onclick="event.stopPropagation(); location.href='/tour/${x.id}'">Подробнее</button></div></div></article>`; }
async function load() { const q = document.querySelector('#search').value, category = document.querySelector('#category').value, sort = document.querySelector('#sort').value; const d = await api(`/catalog?q=${encodeURIComponent(q)}&category=${encodeURIComponent(category)}&sort=${sort}`); document.querySelector('#category').innerHTML = '<option value="">Все категории</option>' + d.categories.map(x => `<option>${x}</option>`).join(''); document.querySelector('#cards').innerHTML = d.items.map(card).join(''); document.querySelector('#count').textContent = `${d.items.length} мест`; drawMap(d.items); }
function drawMap(items) { if (!map) map = L.map('map').setView([58, 60], 3); if (!map._tileLayer) L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {attribution: '© OpenStreetMap'}).addTo(map); markers.forEach(m => m.remove()); markers = items.map(x => L.marker([x.lat, x.lon]).addTo(map).bindPopup(`<img class="popup-img" src="${imageFor(x)}"><b>${x.name}</b><br>${x.city}<br><a href="/tour/${x.id}">Подробнее →</a>`)); }
async function recommend() { const d = await api(`/recommendations?budget=${document.querySelector('#budget').value || 0}&duration=${document.querySelector('#duration').value || 0}`); document.querySelector('#recs').innerHTML = d.items.map(card).join(''); }
async function analytics() { const d = await api('/analytics'); new Chart(document.querySelector('#chart'), {type: 'bar', data: {labels: d.labels, datasets: [{label: 'Средняя цена, ₽', data: d.prices, backgroundColor: '#416b52'}]}, options: {responsive: true, maintainAspectRatio: false}}); }
function openModal(x) { mode = x; document.querySelector('#modal-title').textContent = x === 'login' ? 'Вход' : 'Регистрация'; document.querySelector('#auth-name').style.display = x === 'login' ? 'none' : 'block'; document.querySelector('#modal').style.display = 'flex'; }
function closeModal() { document.querySelector('#modal').style.display = 'none'; }
document.querySelector('#auth-form').onsubmit = async e => { e.preventDefault(); try { const body = {email: document.querySelector('#auth-email').value, password: document.querySelector('#auth-password').value}; if (mode === 'register') body.name = document.querySelector('#auth-name').value; await api(`/auth/${mode}`, {method: 'POST', body: JSON.stringify(body)}); closeModal(); alert('Готово!'); } catch (x) { document.querySelector('#auth-message').textContent = x.message; } };
['search', 'category', 'sort'].forEach(id => document.querySelector('#' + id).onchange = load); document.querySelector('#search').oninput = load; load(); analytics();
