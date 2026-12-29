;(()=>{
 const tabs=[$('mapTab'),$('changeTab'),$('codexLink')],container=$('changes'),pane=$('changeList'),frame=$('chatFrame'),mapPanel=document.querySelector('.panel');
 tabs[1].hidden=!S.live;
 const aside=document.querySelector('.grid aside'),grid=aside.parentNode;
 let savedPanel=1;
 const hashes=['','#changes','#codex'];
 tabs.forEach((t,i)=>t.onclick=()=>{location.hash=hashes[i]});
 function show(){
  let i=hashes.indexOf(location.hash);
  if(i<0||tabs[i].hidden)i=0;
  closeMenu();
  tabs.forEach((t,j)=>t.setAttribute('aria-pressed',i===j));
  mapPanel.hidden=i!==0;container.hidden=i!==1;frame.hidden=i!==2;
  document.querySelector('footer').hidden=!!i;
  if(S.queue&&i===1&&aside.parentNode!==container){
   savedPanel=[...$('side').children].findIndex(b=>b.classList.contains('on'));
   container.append(aside);panel(2);lastReport=null;reports()
  }else if(i!==1&&aside.parentNode===container){
   grid.append(aside);panel(savedPanel);lastReport=null;reports()
  }
  if(!i)requestAnimationFrame(draw);
  if(i===2&&!frame.src)frame.src='codex';
  if(i===1&&!pane.childElementCount)load();
 }
 async function load(){
  const message=el('p',pane,L('正在读取扫描历史…','Loading scan history…'),'caption');
  try{
   const {current:now,previous,error}=await api({op:'history'});
   if(error)throw Error();
   if(!previous.length){
    message.textContent=now.ts+L(' · 已保存首次扫描。下次重新扫描同一位置后，即可查看变化。',' · First scan saved. Rescan the same location to see changes.');return
   }
   pane.replaceChildren();
   const top=el('div',pane,null,'controls comparison');
   const picker=el('label',top,null,'baseline');
   el('span',picker,L('切换基准','Change baseline'));
   const dateText=el('b',picker);
   const dates=el('select',picker);dates.setAttribute('aria-label',L('对比基准','Compare from'));
   previous.forEach(p=>el('option',dates,(p.partial?p.ts.slice(0,10):p.ts)+(p.partial?L('（部分）',' (partial)'):'')));
   const currentDate=el('span',top,null,'currentDate');
   el('span',currentDate,'→');
   el('span',currentDate,L('本次扫描','Current scan'));
   el('b',currentDate,now.ts);
   const total=el('strong',top);
   const bar=el('div',pane,null,'controls'),search=el('input',bar);
   search.type='search';search.placeholder=L('搜索名称或完整路径','Search names or paths');
   const filter=el('select',bar);
   [L('全部变化','All changes'),L('仅增长','Growth'),L('仅减少','Decrease')].forEach(t=>el('option',filter,t));
   const up=el('button',bar,L('返回上级','Up')),home=el('button',bar,L('全部路径','All paths'));
   const note=el('div',pane,null,'caption'),scroll=el('div',pane,null,'scroll'),table=el('table',scroll),head=el('tr',el('thead',table));
   [L('路径 · 点击目录查看下级','Path · Select folder to drill down'),L('上次','Before'),L('本次','Now'),''].forEach(t=>el('th',head,t));
   const body=el('tbody',table),more=el('button',scroll),foot=el('div',pane,null,'caption');
   if(S.queue){table.className='withAI';el('th',head,L('操作','Action'))}
   let rows,scope='',stack=[],shown,offset,descending=true,max;
   const column=head.children[3],sortButton=el('button',column);
   function sortRows(){
    rows.sort((a,b)=>(descending?b.delta-a.delta:a.delta-b.delta)||a.key.length-b.key.length);
    column.setAttribute('aria-sort',descending?'descending':'ascending');
    sortButton.textContent=L('变化量','Change')+(descending?' ↓':' ↑');
    sortButton.title=descending?L('点击按变化量升序排列','Sort ascending'):L('点击按变化量降序排列','Sort descending');
   }
   sortButton.onclick=()=>{descending=!descending;sortRows();render()};
   const signed=d=>(d<0?'−':'+')+fmt(Math.abs(d));
   const pathOf=k=>display((alias?'':S.root.replace(/\/$/,''))+k);
   function compare(){
    dateText.textContent=dates.selectedOptions[0].textContent;
    const old=previous[dates.selectedIndex],a=old.rows,b=now.rows;
    total.textContent=old.partial?L('部分记录','Partial history'):L('扫描占用净变化 ','Net change ')+signed(now.size-old.size);
    rows=[];
    for(const key of new Set([...Object.keys(a),...Object.keys(b)])){
     if(old.partial&&(!a[key]||!b[key]))continue;
     const x=a[key]?.[0],y=b[key]?.[0];
     if(x===null||y===null||x===y)continue;
     rows.push({key,x,y,dir:b[key]?.[1]||a[key]?.[1],delta:(y||0)-(x||0)});
    }
    sortRows();
    foot.textContent=(old.partial?L('历史仅有部分路径。','Partial baseline. '):'')+
     L('目录含子项，请勿累加。大型扫描保留 ≥ 2 MB 项。未记录可能因低于门槛、不存在或访问受限，≈ 为估算。重新扫描后更新。','Folders include descendants. Large scans keep items ≥ 2 MB. Missing entries may be smaller, absent or inaccessible. ≈ indicates estimates. Rescan to update.');
    reset()
   }
   function reset(){scope='';stack=[];search.value='';render()}
   function render(){
    const q=search.value.trim().toLowerCase(),f=filter.selectedIndex;
    shown=rows.filter(r=>(!scope||(r.key.startsWith(scope+'/')&&(q||!r.key.slice(scope.length+1).includes('/'))))&&(!q||pathOf(r.key).toLowerCase().includes(q))&&(!f||(f===1?r.delta>0:r.delta<0)));
    up.disabled=!stack.length;
    note.textContent=(scope?pathOf(scope):display(S.root))+' · '+shown.length.toLocaleString()+L(' 项变化',' changes');
    body.replaceChildren();scroll.scrollTop=0;offset=0;max=shown.reduce((m,r)=>Math.max(m,Math.abs(r.delta)),1);append();
    if(!shown.length)el('td',el('tr',body),L('没有符合条件的变化记录','No matching changes')).colSpan=head.children.length
   }
   function append(){

    for(const {key,x,y,delta,dir} of shown.slice(offset,offset+100)){
     const tr=el('tr',body),td=el('td',tr),name=el(dir?'button':'b',td,key.split('/').pop()+(dir?' ›':''));
     td.title=pathOf(key);el('small',td,td.title);
     if(dir)name.onclick=()=>{stack.push([scope,search.value]);scope=key;search.value='';render()};
     for(const size of [x,y])el('td',tr,size==null?L('未记录','Missing'):fmt(size));
     const change=el('td',tr,(x==null||y==null?'≈ ':'')+signed(delta));
     change.style.color=delta>0?'#bb4a23':'#195dc8';
     el('i',change).style.width=Math.abs(delta)/max*100+'%';
     if(S.queue){
      const action=el('button',el('td',tr),L('AI 分析','AI analysis'),'analyze');
      action.title=L('按名称权限发送两次扫描的统计，使用 CLI 额度','Send comparison using your name sharing settings and CLI quota');
      action.onclick=async()=>{
       if(sending)return;
       action.disabled=true;
       try{await submitRequest({op:'changeReview',key,baseline:previous[dates.selectedIndex].id})}
       finally{action.disabled=false}
      }
     }
    }
    offset+=100;more.hidden=shown.length<=offset;more.textContent=L('加载更多','Load more')
   }
   more.onclick=append;search.oninput=filter.onchange=render;dates.onchange=compare;home.onclick=reset;
   up.onclick=()=>{[scope,search.value]=stack.pop();render()};compare()
  }catch{
   pane.replaceChildren();el('p',pane,L('读取历史失败，请检查本机服务和目录权限。','Check local service and history permissions.'),'caption');
   el('button',pane,L('重试','Retry')).onclick=()=>{pane.replaceChildren();load()}
  }
 }
 addEventListener('hashchange',show);show()
})();
