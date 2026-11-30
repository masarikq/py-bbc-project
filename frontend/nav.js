async function updateNavigation(){
  const nav=document.querySelector('#main-nav');
  if(!nav)return;
  if(!document.querySelector('link[href="/nav.css"]')){const link=document.createElement('link');link.rel='stylesheet';link.href='/nav.css';document.head.appendChild(link)}
  try{
    const response=await fetch('/api/auth/me');
    const data=await response.json();
    const user=data.authenticated?data.user:null;
    nav.innerHTML=`<a href="/#catalog">Каталог</a><a href="/#map">Карта</a><a href="/trips">Мои маршруты</a>${user?`<a class="profile-link" href="/profile"><img src="${user.avatar_url}" onerror="this.src='/static/images/default-avatar.png'">${user.name}</a><button class="outline" onclick="logoutUser()">Выйти</button>`:'<button class="outline" onclick="openModal&&openModal(\'login\')">Войти</button><button onclick="openModal&&openModal(\'register\')">Регистрация</button><a href="/profile">Мой профиль</a>'}`;
  }catch(_){nav.innerHTML='<a href="/">Каталог</a><a href="/profile">Мой профиль</a>'}
}
async function logoutUser(){await fetch('/api/auth/logout',{method:'POST'});location.href='/'}
document.addEventListener('DOMContentLoaded',updateNavigation);
