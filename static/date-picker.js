"use strict";

// Keep calendar dates as plain fields; never parse stored YYYY-MM-DD as a UTC instant.
(() => {
  const inputs = [...document.querySelectorAll('.questionnaire-panel input[type="date"],.questionnaire-panel input[type="month"]')];
  if (!inputs.length || typeof HTMLDialogElement === 'undefined' || !HTMLDialogElement.prototype.showModal) return;
  const weekdays = ['일','월','화','수','목','금','토'];
  const daysInMonth = (y,m) => [31, y%4===0 && (y%100!==0 || y%400===0) ? 29:28,31,30,31,30,31,31,30,31,30,31][m-1];
  const iso = ({y,m,d}) => `${String(y).padStart(4,'0')}-${String(m).padStart(2,'0')}-${String(d).padStart(2,'0')}`;
  function parse(value) {
    if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) return null;
    const [y,m,d] = value.split('-').map(Number);
    return y>=1 && y<=9999 && m>=1 && m<=12 && d>=1 && d<=daysInMonth(y,m) ? {y,m,d}:null;
  }
  function today() { const now = new Date(); return {y:now.getFullYear(),m:now.getMonth()+1,d:now.getDate()}; }
  function weekday({y,m,d}) {
    const offsets = [0,3,2,5,0,3,5,1,4,6,2,4];
    if (m<3) y--;
    return (y+Math.floor(y/4)-Math.floor(y/100)+Math.floor(y/400)+offsets[m-1]+d)%7;
  }
  function shiftMonth(date, amount) {
    const total = (date.y-1)*12 + date.m-1 + amount;
    if (total<0 || total>=9999*12) return date;
    const y = Math.floor(total/12)+1, m = total%12+1;
    return {y,m,d:Math.min(date.d,daysInMonth(y,m))};
  }
  function shiftDay(date, amount) {
    let result = {...date};
    for (let n=0;n<Math.abs(amount);n++) {
      if (amount>0) {
        if (result.d<daysInMonth(result.y,result.m)) result.d++;
        else if (result.y!==9999 || result.m!==12) result = {...shiftMonth({...result,d:1},1),d:1};
      } else if (result.d>1) result.d--;
      else if (result.y!==1 || result.m!==1) { result=shiftMonth(result,-1); result.d=daysInMonth(result.y,result.m); }
    }
    return result;
  }

  const dialog = document.createElement('dialog');
  dialog.className = 'court-calendar';
  dialog.id = 'court-calendar';
  dialog.setAttribute('aria-labelledby','court-calendar-title');
  dialog.innerHTML = `<h2 id="court-calendar-title">날짜 선택</h2>
    <div class="calendar-heading"><button type="button" data-calendar-prev aria-label="이전 달">‹</button>
      <button type="button" data-calendar-year aria-expanded="false" aria-controls="calendar-years"></button>
      <button type="button" data-calendar-month aria-expanded="false" aria-controls="calendar-months"></button>
      <button type="button" data-calendar-next aria-label="다음 달">›</button></div>
    <div id="calendar-years" class="calendar-years" role="group" aria-label="연도 선택" hidden></div>
    <div id="calendar-months" class="calendar-months" role="group" aria-label="월 선택" hidden></div>
    <div class="calendar-weekdays" aria-hidden="true">${weekdays.map(day=>`<span>${day}</span>`).join('')}</div>
    <div class="calendar-days" role="group" aria-label="날짜 선택"></div>
    `;
  document.body.append(dialog);
  const yearButton = dialog.querySelector('[data-calendar-year]');
  const monthButton = dialog.querySelector('[data-calendar-month]');
  const years = dialog.querySelector('.calendar-years');
  const months = dialog.querySelector('.calendar-months');
  const grid = dialog.querySelector('.calendar-days');
  const previous = dialog.querySelector('[data-calendar-prev]');
  const next = dialog.querySelector('[data-calendar-next]');
  let activeInput = null, focusDate = today(), view = 'days', yearStart = 1;
  const yearPage = y => Math.max(1,Math.min(9988,Math.floor((y-1)/12)*12+1));
  const defaultView = () => activeInput.type === 'month' ? 'months':'days';
  function inputDate(value, endOfMonth=false) {
    const date=parse(activeInput.type==='month' && value ? value+'-01':value);
    return date && endOfMonth && activeInput.type==='month' ? {...date,d:daysInMonth(date.y,date.m)}:date;
  }
  function limits() { return {min:inputDate(activeInput.min),max:inputDate(activeInput.max,true)}; }
  function allowed(date) {
    const {min,max} = limits(), value=iso(date);
    return (!min || value>=iso(min)) && (!max || value<=iso(max));
  }
  function monthAllowed(y,m) {
    const {min,max}=limits();
    return (!min || iso({y,m,d:daysInMonth(y,m)})>=iso(min)) && (!max || iso({y,m,d:1})<=iso(max));
  }
  function yearAllowed(y) {
    const {min,max}=limits();
    return (!min || y>=min.y) && (!max || y<=max.y);
  }
  function constrain(date) {
    const {min,max} = limits();
    if (min && iso(date)<iso(min)) return min;
    if (max && iso(date)>iso(max)) return max;
    return date;
  }
  function render(focus=false) {
    const monthOnly=activeInput.type==='month';
    dialog.querySelector('h2').textContent=monthOnly ? '연·월 선택':'날짜 선택';
    yearButton.textContent=`${focusDate.y}년`;
    monthButton.textContent=`${focusDate.m}월`;
    yearButton.setAttribute('aria-expanded',String(view==='years'));
    monthButton.setAttribute('aria-expanded',String(view==='months'));
    years.hidden=view!=='years'; months.hidden=view!=='months';
    grid.hidden=view!=='days'; dialog.querySelector('.calendar-weekdays').hidden=view!=='days';
    years.replaceChildren();
    for (let y=yearStart;y<yearStart+12;y++) {
      const button=document.createElement('button'); button.type='button'; button.textContent=`${y}년`; button.dataset.year=y;
      button.setAttribute('aria-pressed',String(y===focusDate.y)); button.disabled=!yearAllowed(y);
      button.addEventListener('click',()=>{
        focusDate={...focusDate,y,d:Math.min(focusDate.d,daysInMonth(y,focusDate.m))};
        view=defaultView(); render(true);
      });
      years.append(button);
    }
    for (let m=1;m<=12;m++) {
      const button=months.children[m-1], value=`${String(focusDate.y).padStart(4,'0')}-${String(m).padStart(2,'0')}`;
      button.setAttribute('aria-label',`${focusDate.y}년 ${m}월`);
      button.setAttribute('aria-pressed',String(m===focusDate.m));
      button.toggleAttribute('aria-current',monthOnly && iso(today()).slice(0,7)===value);
      if (button.hasAttribute('aria-current')) button.setAttribute('aria-current','date');
      button.disabled=!monthAllowed(focusDate.y,m);
    }
    grid.setAttribute('aria-label',`${focusDate.y}년 ${focusDate.m}월 날짜 선택`);
    grid.replaceChildren();
    const first=weekday({...focusDate,d:1}), selected=activeInput.value, now=iso(today());
    for (let n=0;n<first;n++) { const blank=document.createElement('span'); blank.setAttribute('aria-hidden','true'); grid.append(blank); }
    for (let d=1;d<=daysInMonth(focusDate.y,focusDate.m);d++) {
      const date={...focusDate,d}, value=iso(date), button=document.createElement('button');
      button.type='button'; button.textContent=d; button.dataset.date=value;
      button.setAttribute('aria-label',`${date.y}년 ${date.m}월 ${d}일 ${weekdays[weekday(date)]}요일`);
      button.setAttribute('aria-pressed',String(value===selected));
      if (value===now) button.setAttribute('aria-current','date');
      button.disabled=!allowed(date); button.tabIndex=d===focusDate.d ? 0:-1;
      button.addEventListener('click',()=>commit(value)); grid.append(button);
    }
    if (view==='years') {
      previous.setAttribute('aria-label','이전 12년'); next.setAttribute('aria-label','다음 12년');
      previous.disabled=yearStart===1; next.disabled=yearStart===9988;
    } else if (view==='months') {
      previous.setAttribute('aria-label','이전 연도'); next.setAttribute('aria-label','다음 연도');
      previous.disabled=focusDate.y===1 || !yearAllowed(focusDate.y-1);
      next.disabled=focusDate.y===9999 || !yearAllowed(focusDate.y+1);
    } else {
      previous.setAttribute('aria-label','이전 달'); next.setAttribute('aria-label','다음 달');
      const before=shiftMonth(focusDate,-1), after=shiftMonth(focusDate,1);
      previous.disabled=iso(before)===iso(focusDate) || !monthAllowed(before.y,before.m);
      next.disabled=iso(after)===iso(focusDate) || !monthAllowed(after.y,after.m);
    }
    if (focus) {
      const group=view==='years' ? years:view==='months' ? months:grid;
      const target=view==='days' ? group.querySelector(`[data-date="${iso(focusDate)}"]`):group.querySelector('[aria-pressed=true]');
      (target && !target.disabled ? target:group.querySelector('button:not(:disabled)') || yearButton).focus({preventScroll:true});
    }
    if (dialog.open) position();
  }
  function commit(value) {
    if (value && (!parse(value) || !allowed(parse(value)))) return;
    activeInput.value=activeInput.type==='month' && value ? value.slice(0,7):value;
    activeInput.dispatchEvent(new Event('input',{bubbles:true}));
    activeInput.dispatchEvent(new Event('change',{bubbles:true}));
    dialog.close();
  }
  function position() {
    if (!dialog.open || !activeInput) return;
    const viewport=window.visualViewport;
    const width=viewport?.width || innerWidth, height=viewport?.height || innerHeight;
    const left=viewport?.offsetLeft || 0, topEdge=viewport?.offsetTop || 0;
    dialog.style.maxWidth=`${Math.max(0,width-16)}px`;
    dialog.style.maxHeight=`${Math.max(0,height-16)}px`;
    const anchor=activeInput.getBoundingClientRect(), size=dialog.getBoundingClientRect();
    let top=anchor.bottom+8;
    if (top+size.height>topEdge+height-8) top=anchor.top-size.height-8;
    if (top<topEdge+8) top=topEdge+Math.max(8,(height-size.height)/2);
    dialog.style.top=`${Math.min(top,topEdge+height-size.height-8)}px`;
    dialog.style.left=`${Math.max(left+8,Math.min(anchor.left,left+width-size.width-8))}px`;
  }
  function open(input) {
    if (input.disabled || input.readOnly || input.closest('[hidden]')) return;
    activeInput=input; focusDate=constrain(inputDate(input.value)||today());
    view=defaultView(); yearStart=yearPage(focusDate.y); render();
    if (!dialog.open) dialog.showModal();
    position(); render(true);
  }
  for (let m=1;m<=12;m++) {
    const button=document.createElement('button'); button.type='button'; button.textContent=`${m}월`; button.dataset.month=m;
    button.addEventListener('click',()=>{
      focusDate=constrain({...focusDate,m,d:Math.min(focusDate.d,daysInMonth(focusDate.y,m))});
      if (activeInput.type==='month') { commit(iso(focusDate)); return; }
      view='days'; render(true);
    });
    months.append(button);
  }
  yearButton.addEventListener('click',()=>{
    view=view==='years' ? defaultView():'years'; yearStart=yearPage(focusDate.y); render(true);
  });
  monthButton.addEventListener('click',()=>{
    view=view==='months' ? defaultView():'months'; render(true);
  });
  function navigate(amount) {
    if (view==='years') yearStart=Math.max(1,Math.min(9988,yearStart+amount*12));
    else if (view==='months') {
      const y=focusDate.y+amount;
      focusDate={...focusDate,y,d:Math.min(focusDate.d,daysInMonth(y,focusDate.m))};
    } else focusDate=constrain(shiftMonth(focusDate,amount));
    render();
  }
  previous.addEventListener('click',()=>navigate(-1));
  next.addEventListener('click',()=>navigate(1));
  grid.addEventListener('keydown',event=>{
    if (event.altKey || event.ctrlKey || event.metaKey) return;
    let date;
    if (event.key==='ArrowLeft') date=shiftDay(focusDate,-1);
    else if (event.key==='ArrowRight') date=shiftDay(focusDate,1);
    else if (event.key==='ArrowUp') date=shiftDay(focusDate,-7);
    else if (event.key==='ArrowDown') date=shiftDay(focusDate,7);
    else if (event.key==='Home') date=shiftDay(focusDate,-weekday(focusDate));
    else if (event.key==='End') date=shiftDay(focusDate,6-weekday(focusDate));
    else if (event.key==='PageUp') date=shiftMonth(focusDate,event.shiftKey ? -12:-1);
    else if (event.key==='PageDown') date=shiftMonth(focusDate,event.shiftKey ? 12:1);
    else return;
    event.preventDefault(); focusDate=constrain(date); render(true);
  });
  dialog.addEventListener('close',()=>{ if (activeInput && !activeInput.disabled && !activeInput.closest('[hidden]')) activeInput.focus({preventScroll:true}); });
  dialog.addEventListener('click',event=>{
    if (event.target!==dialog) return;
    const r=dialog.getBoundingClientRect();
    if (event.clientX<r.left || event.clientX>r.right || event.clientY<r.top || event.clientY>r.bottom) dialog.close();
  });
  let placementFrame;
  function reposition() {
    cancelAnimationFrame(placementFrame);
    placementFrame=requestAnimationFrame(position);
  }
  window.addEventListener('resize',reposition);
  window.visualViewport?.addEventListener('resize',reposition);
  window.visualViewport?.addEventListener('scroll',reposition);
  for (const input of inputs) {
    const wrapper=document.createElement('span'); wrapper.className='date-input-wrap';
    const trigger=document.createElement('button'); trigger.type='button'; trigger.className='date-picker-open';
    trigger.setAttribute('aria-label',`${input.labels?.[0]?.querySelector('span')?.textContent.trim() || '날짜'} 달력 열기`);
    trigger.setAttribute('aria-haspopup','dialog'); trigger.setAttribute('aria-controls',dialog.id);
    trigger.innerHTML='<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 5h16v16H4ZM8 2v6m8-6v6M4 10h16m-12 4h2m4 0h2m-8 4h2"/></svg>';
    input.before(wrapper); wrapper.append(input,trigger); input.dataset.courtDate='';
    trigger.disabled=input.disabled;
    input.addEventListener('click',event=>{ event.preventDefault(); open(input); });
    input.addEventListener('keydown',event=>{ if ((event.altKey && event.key==='ArrowDown') || event.key===' ') { event.preventDefault(); open(input); } });
    trigger.addEventListener('click',event=>{ event.preventDefault(); open(input); });
    new MutationObserver(()=>{ trigger.disabled=input.disabled; if (input.disabled && activeInput===input && dialog.open) dialog.close(); }).observe(input,{attributes:true,attributeFilter:['disabled']});
  }
})();
