let provider='openai'
const serviceName=()=>provider==='claude'?'Claude (Anthropic)':'ChatGPT (OpenAI)'
const $=id=>document.getElementById(id);
const icons={
folder:'M2 6h8l2 2h10v12H2z M2 11h20',file:'M5 3h10l4 4v14H5z M14 3v6h5 M9 13h6m-6 4h5',
code:'M7 7l-5 5 5 5m10-10 5 5-5 5M14 4l-4 16',panel:'M3 4h18v16H3z M14 4v16',
play:'M6 4l13 8-13 8z',enter:'M20 5v10H4m5-5-5 5 5 5',up:'M12 20V4m-7 7 7-7 7 7',
download:'M12 3v12m-5-5 5 5 5-5M4 16v4h16v-4',spark:'M10 3Q11 12 19 13Q11 14 10 22Q9 14 1 13Q9 12 10 3ZM19 2v6m-3-3h6',
copy:'M8 8h12v13H8z M4 16V3h12',trash:'M4 6h16M9 6V3h6v3M6 6l1 15h10l1-15M10 10v7m4-7v7',
lock:'M5 10h14v11H5zM8 10V7a4 4 0 0 1 8 0v3'}
document.querySelectorAll('[data-icon]').forEach(b=>b.insertAdjacentHTML('afterbegin','<svg width="17" height="17" viewBox="0 0 24 24" stroke="currentColor" fill="none" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round"><path d="'+icons[b.dataset.icon]+'"/></svg>'))
const code=$('code'),cmd=$('cmd'),out=$('output'),preview=$('preview');
let state,records=[],busy=false,hist=false,idx=0,timer,dirty=false;
function el(tag,text,cls=''){let n=document.createElement(tag);n.textContent=text;n.className=cls;return n}
function toast(t){clearTimeout(timer);$('toast').textContent=t;$('toast').hidden=false;timer=setTimeout(()=>$('toast').hidden=true,4300)}
async function request(op,params={}){
 if(busy)return;
 busy=true;$('status').textContent=op==='file'?'파일 선택 중':'처리 중…';$('status').classList.add('wait');
 $('run').disabled=true;
 try{
 const r=await fetch('/api',{method:'POST',headers:{'Content-Type':'application/json','X-Session':'__TOKEN__'},body:JSON.stringify({op,...params,provider:params.provider||provider})})
 if(!r.ok)throw Error('서버 연결을 확인하세요. 페이지를 새로고침해 주세요.')
 const d=await r.json();if(d.error)throw Error(d.error);if(d.state)state=d.state;return d
 }catch(e){toast(String(e.message).slice(0,450))}
 finally{busy=false;$('run').disabled=false;$('status').textContent=state?.engine||'연결 실패';$('status').classList.remove('wait')}
}
function paint(){
 const text=code.value;
 $('lines').textContent=text.split('\n').map((_,i)=>i+1).join('\n')+'\n ';
 $('color').replaceChildren()
 for(const line of text.split('\n')){
 if(/^\s*\*/.test(line))$('color').append(el('span',line,'comment'))
 else for(const word of line.split(/(".*?"|\/\/.*|\b(?:regress|reg|generate|gen|sysuse|use|clear|replace|drop|keep|describe|summarize|sum|tabulate|import|scatter|histogram|correlate|list|if|vce|robust)\b)/g)){
 $('color').append(el('span',word,word.startsWith('"')?'string':word.startsWith('//')?'comment':/^(robust|vce|clear)$/.test(word)?'opt':/^[a-z]+$/.test(word)?'keyword':''))
 }
 $('color').append('\n')
 }
 $('color').append(' ');sync()
}
function sync(){
 $('lines').scrollTop=$('color').scrollTop=code.scrollTop;$('color').scrollLeft=code.scrollLeft
 const lines=code.value.slice(0,code.selectionStart).split('\n');$('position').textContent=lines.length+'행  '+(lines.at(-1).length+1)+'열'
}
code.oninput=()=>{dirty=true;paint()};code.onscroll=code.onkeyup=code.onclick=sync;paint()
function appendCode(t,automatic=false){
 if(!automatic&&window.book?.active){window.book.insert(t);return}
 const end=code.value.length
 const sep=end&&!code.value.endsWith('\n')?'\n':''
 code.setRangeText(sep+t+'\n',end,end,automatic&&document.activeElement===code?'preserve':'end')
 if(!automatic)code.focus()
 code.oninput()
 if(!automatic||document.activeElement!==code){code.scrollTop=code.scrollHeight;code.scrollLeft=0;sync()}
 toast(automatic?'실행한 명령을 Do-file에 기록했습니다.':'편집기에 추가했습니다.')
}
function recordExecution(item,fromPrompt){
 window.book?.invalidate()
 records.push(item);update();tab('result');log(item)
 if(fromPrompt&&!item.failed)appendCode(item.code,true)
}
function list(){
 const q=$('filter').value.toLowerCase(),box=$('list');box.replaceChildren()
 if(hist){for(const r of [...records].reverse()){
 if(!r.code.toLowerCase().includes(q))continue;
 const b=el('button',r.code,r.failed?'fail':'');b.title=r.code;b.onclick=()=>appendCode(r.code);box.append(b)
 }}else for(const [name,type,label] of state.variables){
 if(!(name+' '+label).toLowerCase().includes(q))continue;
 const str=type.startsWith('str'),b=el('button',name);b.prepend(el('em',type),el('i',str?'Aa':'#',str?'str':''));b.title=label+' · 명령창에 삽입';
 b.onclick=()=>{if(window.book?.active){window.book.variable(name);return}cmd.focus();cmd.setRangeText((cmd.selectionStart&&!/\s$/.test(cmd.value.slice(0,cmd.selectionStart))?' ':'')+name,cmd.selectionStart,cmd.selectionEnd,'end')};box.append(b)
 }
}
function update(){
 $('filename').textContent=state.file||'메모리 데이터';$('counts').textContent='관측치 '+state.n.toLocaleString()+'개  ·  변수 '+state.variables.length+'개';$('cwd').textContent=state.cwd;idx=records.length;list()
 const examples=$('examples');examples.replaceChildren()
 const nums=state.variables.filter(v=>!v[1].startsWith('str')).map(v=>v[0]),v=nums.slice(0,3)
 for(const [title,t] of [['데이터 구조 확인','describe'],['기초통계 요약','summarize '+v.join(' ')],v.length>1&&['강건 표준오차 회귀','regress '+v.join(' ')+', vce(robust)'],v.length>1&&['산점도 그리기','scatter '+v.slice(0,2).join(' ')]].filter(Boolean)){
 let b=el('button',title);b.append(el('code',t));b.onclick=()=>appendCode(t);examples.append(b)
 }
}
function log(r){const b=el('b','. '+r.code);out.append(b,el('pre',r.text||'실행 완료',r.failed?'fail':''));out.scrollTop=out.scrollHeight}
function tab(id){for(const n of ['result','data','plot'])$(n).classList.toggle('active',n===id);out.hidden=id!=='result';preview.hidden=!out.hidden;$('copy').hidden=$('clean').hidden=out.hidden}
async function execute(t,fromPrompt=false){
 if(busy||!t.trim())return;
 if(state?.n&&/(^|\n)\s*(?:clear\b|(?:sysuse|use|import|webuse)\b.*\bclear\b)/i.test(t)&&!confirm('현재 메모리 데이터를 교체합니다. 저장하지 않은 변경 내용이 사라질 수 있습니다. 계속할까요?'))return;
 const d=await request('run',{code:t.trim()});if(!d)return;
 recordExecution(d.item,fromPrompt)
 const lastLine=t.trim().split('\n').at(-1).trim()
 if(!d.item.failed&&graphLine.test(lastLine))await plot(lastLine)
 else if(/^(use|sysuse|clear|import|webuse)\b/m.test(t))selectGraph(null)
 return true
}
$('run').onclick=()=>execute(code.value.slice(code.selectionStart,code.selectionEnd)||code.value)
code.onkeydown=e=>{if(e.ctrlKey&&e.key.toLowerCase()==='d'){e.preventDefault();$('run').click()}}
$('console').onsubmit=async e=>{e.preventDefault();const t=cmd.value;if(await execute(t,true)&&cmd.value===t)cmd.value=''}
cmd.onkeydown=e=>{if(['ArrowUp','ArrowDown'].includes(e.key)){e.preventDefault();idx=Math.min(records.length,Math.max(0,idx+(e.key==='ArrowUp'?-1:1)));cmd.value=records[idx]?.code.replaceAll('\n',' ')||''}}
$('result').onclick=()=>tab('result')
async function rows(start){
 const d=await request('rows',{start});if(!d)return;tab('data');preview.replaceChildren()
 const nav=el('nav',(state.n?start+1:0)+'–'+(start+d.rows.length)+' / '+state.n+(state.variables.length>80?' · 앞 80열':''))
 for(const [name,pos] of [['이전',start-50],['다음',start+50]]){let b=el('button',name);b.disabled=pos<0||pos>=state.n;b.onclick=()=>rows(pos);nav.append(b)}
 let table=el('table','');function row(a,tag){let tr=el('tr','');a.forEach(x=>tr.append(el(tag,x)));table.append(tr)}
 row(['#',...state.variables.slice(0,80).map(x=>x[0])],'th');d.rows.forEach((r,i)=>row([start+i+1,...r],'td'));preview.append(nav,table);preview.scrollTop=0
}
$('data').onclick=()=>rows(0)
function localStyle(text){
 const colorMap={빨강:'red',빨간색:'red',빨갛게:'red',빨간:'red',적색:'red',파랑:'blue',파란색:'blue',파란:'blue',파랗게:'blue',하늘색:'eltblue',청색:'blue',남색:'navy',진청색:'navy',초록:'green',초록색:'green',녹색:'green',주황색:'orange',주황:'orange',노란색:'yellow',노랑:'yellow',보라색:'purple',보라:'purple',검정색:'black',검정:'black',검은색:'black',흰색:'white',흰:'white',하얀색:'white',회색:'gs8',분홍색:'pink',갈색:'brown',청록색:'teal'}
 const out={},names={title:'제목',subtitle:'부제목',xtitle:'가로축',ytitle:'세로축',note:'주석',color:'기본 색상',linecolor:'회귀선',background:'배경'}
 const fields=/(?:부제목|부제|주석|(?:[xyXY]|가로|세로)\s*축(?:\s*(?:이름|제목|라벨|레이블))?|제목|회귀선|추세선|직선|배경|마커|막대|점(?=은|을|의|\s|색)|색상)(?:의?\s*색상?)?\s*(?:은|는|을|를|:|=)?\s*/gu
 const hits=Array.from(text.matchAll(fields))
 for(let i=0;i<hits.length;i++){
  const hit=hits[i],tag=hit[0].trim().toLowerCase()
  let v=text.slice(hit.index+hit[0].length,hits[i+1]?.index).trim()
  const key=tag.startsWith('부제')?'subtitle':tag.startsWith('제목')?'title':tag.startsWith('주석')?'note':/^(x|가로)/.test(tag)?'xtitle':/^(y|세로)/.test(tag)?'ytitle':/^(회귀선|추세선|직선)/.test(tag)?'linecolor':tag.startsWith('배경')?'background':'color'
  v=v.replace(/[,.，\s]+$/,'').replace(/(?:으로|로)?\s*(?:바꿔|수정|변경|해|설정|만들어|그려|지정).*$/,'').replace(/(?:으로|로|하고|이고|,|，|\s)+$/,'').trim()
  const quote=v.match(/^["'“‘]([^"'”’]+)["'”’]/)
  if(quote)v=quote[1]
  if(/^(삭제|없애|제거)/.test(v))v=''
  else if(['linecolor','color','background'].includes(key)){
   const c=Object.keys(colorMap).find(x=>v.startsWith(x))
   v=c?colorMap[c]:v.toLowerCase()
   if(!/^[a-z_]+[0-9]*$/.test(v))return null
  }else if(!v||v.length>100)return null
  out[key]=v
 }
 if(!hits.length||/분석|설명|어떻게|해석|방법|새로 만들|새 그래프/.test(text))return null
 return {style:out,summary:Object.entries(out).map(([k,v])=>names[k]+' → '+(v||'삭제')).join('\n')}
}

let activeGraph=null
const graphLine=/^(?:scatter|histogram|twoway|line|kdensity|graph (?:bar|hbar|box))\s/
function graphTarget(source){
 const lines=code.value.split('\n'),hits=[]
 lines.forEach((line,i)=>{if(line.trim()===source)hits.push(i)})
 if(hits.length===1)return hits[0]
 if(hits.length>1){
   const at=code.value.slice(0,code.selectionStart).split('\n').length-1
   if(hits.includes(at)&&code.selectionEnd>code.selectionStart)return at
 }
 return -1
}
function selectGraph(g){
 activeGraph=g
 $('targetGraph').textContent=g?'수정 대상 · '+g.code:'그래프 줄을 선택해 수정'
 $('targetGraph').title=g?.code||'편집기에서 그래프 명령 한 줄을 선택하세요.'
}
function graphContext(){
 const selected=code.value.slice(code.selectionStart,code.selectionEnd).trim()
 if(selected&&!selected.includes('\n')&&graphLine.test(selected)&&graphTarget(selected)>=0){
   if(activeGraph?.code!==selected)selectGraph({code:selected})
 }
 return activeGraph
}
function replaceGraph(g,index,item){
 const lines=code.value.split('\n')
 const offset=lines.slice(0,index).reduce((n,s)=>n+s.length+1,0)+lines[index].indexOf(g.code)
 code.setRangeText(item.code,offset,offset+g.code.length,'end')
 code.oninput()
 code.scrollTop=Math.max(0,(index-2)*24);code.scrollLeft=0;sync()
 g.code=item.code
 toast('Do-file '+(index+1)+'행을 수정했습니다.')
}

async function plot(source){
 const d=await request('graph');if(!d)return;
 if(typeof source==='string')selectGraph({code:source,png:d.png})
 showGraph(d.png,activeGraph?.code||'현재 Stata 그래프')
}
function showGraph(png,title){
 tab('plot')
 const img=new Image();img.src='data:image/png;base64,'+png;img.alt=title
 const a=el('a','PNG 저장');a.href=img.src;a.download='graph.png'
 const nav=el('nav','');nav.append(a,el('code',title))
 preview.replaceChildren(nav,img);preview.scrollTop=0

}
$('plot').onclick=()=>activeGraph?.png?showGraph(activeGraph.png,activeGraph.code):plot()
$('filter').oninput=list
for(const id of ['vars','past'])$(id).onclick=()=>{hist=id==='past';$('vars').classList.toggle('active',!hist);$('past').classList.toggle('active',hist);$('filter').value='';$('filter').placeholder=hist?'기록 검색':'변수 검색';list()}
$('clean').onclick=()=>out.replaceChildren()
$('copy').onclick=async()=>{await navigator.clipboard.writeText(out.innerText);toast('결과를 복사했습니다.')}
$('side').onclick=()=>document.querySelector('main').classList.toggle('closed')
$('open').onclick=async()=>{const d=await request('file');if(d?.code){if(window.book?.active){window.book.insert(d.code);return}cmd.value=d.code;cmd.focus();toast('명령을 확인하고 Enter를 눌러 불러오세요.')}}
$('importDo').onclick=()=>$('upload').click()
$('upload').onchange=async e=>{let f=e.target.files[0];if(f&&(!dirty||confirm('편집기 내용을 교체할까요?'))){selectGraph(null);code.value=await f.text();$('title').lastChild.textContent=f.name;dirty=false;paint()}e.target.value=''}
$('save').onclick=()=>{const a=el('a','');a.href=URL.createObjectURL(new Blob([code.value],{type:'text/plain;charset=utf-8'}));a.download=$('title').textContent.trim();a.click();setTimeout(()=>URL.revokeObjectURL(a.href),5000);dirty=false}
onbeforeunload=e=>{if(dirty||window.book?.dirty){e.preventDefault();e.returnValue=true}}
$('split').onpointerdown=e=>{const s=e.currentTarget;s.setPointerCapture(e.pointerId);s.onpointermove=e=>{let a=document.querySelector('article');a.style.height=Math.min(a.parentNode.clientHeight-190,e.clientY-a.getBoundingClientRect().top)+'px'};s.onlostpointercapture=()=>s.onpointermove=null}
request('state').then(d=>{if(d){records=d.history;initAI(d.configured);update();records.forEach(log)}})
const messages=[],ask=$('ask'),thread=$('thread')
function initAI(ready){
 $('providerLabel').textContent=$('provider').selectedOptions[0].textContent
 if(!ready){
  document.querySelector('.badge').textContent='키 미설정'
  ask.disabled=$('send').disabled=true;ask.placeholder='설정에서 API 키를 입력하세요'
  mode();return
 }
 document.querySelector('.badge').textContent='키 설정됨'
 mode()
 ask.disabled=$('send').disabled=false;ask.placeholder='분석 질문 입력 · Shift+Enter 줄바꿈'
}
function bubble(role,t){
 const box=el('div','',role)
 if(role==='user')box.textContent=t
 else t.split(/```(?:stata|do)?[ \t]*\n([\s\S]*?)```/gi).forEach((v,i)=>{
 if(i%2){const b=el('button','편집기에 추가');b.onclick=()=>appendCode(v.trim());box.append(el('pre',v.trim()),b)}
 else box.append(v)
 })
 thread.append(box);thread.scrollTop=thread.scrollHeight;return box
}
$('resetChat').onclick=()=>{messages.length=0;thread.replaceChildren();thread.hidden=true;document.querySelector('.intro').hidden=false;$('last').checked=false;mode()}
let stopped=false
$('stop').onclick=()=>{stopped=true;$('stop').textContent='중지 중'}
function mode(){
 $('schema').disabled=$('schema').checked=$('agent').checked
 document.querySelector('.intro p').textContent=$('agent').checked?(window.book?.active?'새 분석은 마지막 커서 위치에 추가합니다. 기존 분석은 블록의 AI 수정 버튼을 누른 뒤 변경할 내용을 입력하세요.':'통계와 그래프를 최대 5단계까지 실행합니다. 변수명과 텍스트 결과를 '+serviceName()+'에 보냅니다. 아래 예제는 편집기에 추가됩니다.'):'대화와 선택한 첨부만 '+serviceName()+'에 보냅니다. 명령을 자동 실행하지 않습니다.'
}
$('agent').onchange=mode;mode()
$('send').onclick=async()=>{
 const t=ask.value.trim(),agent=$('agent').checked;if(!t||busy||!state)return
 const ctx=[],steps=[]
 const notebook=agent&&window.book?.active?window.book:null
 if(notebook&&await notebook.revise(t))return
 const scope=notebook?.promptScope(),scopeInfo=notebook?.scopeText(scope)
 if(scopeInfo)ctx.push(scopeInfo)
 let target=agent&&!notebook?graphContext():null
 const originalSelection=code.value
 if(target)ctx.push('그래프 수정 대상: '+target.code)
 if(agent)ctx.push('관측치 '+state.n+' · 변수명과 형식 '+state.variables.map(v=>v[0]+':'+v[1]).join(' ').slice(0,3000))
 else if($('schema').checked)ctx.push('변수명 '+state.variables.map(v=>v[0]).join(' ').slice(0,3000))
 if($('last').checked&&records.length)ctx.push(('Stata 출력\n'+records.at(-1).code+'\n'+records.at(-1).text).slice(0,6800))
 const local=target&&localStyle(t)
 if(local&&!confirm('로컬 Stata에서 그래프를 다시 그리고 Do-file의 기존 명령을 바꿉니다.\n'+target.code+'\n\n'+local.summary))return
 const destination=notebook?notebook.destination()+'에 Stata 블록과 결과, Markdown 해석을 추가합니다.':'새 명령은 Do-file 끝에 추가하고 그래프 수정은 해당 줄을 교체합니다.'
 if(!local&&ctx.length&&!confirm((agent?'현재 Stata 세션에서 통계·그래프 명령을 최대 5회 실행하고 '+destination+' 최근 대화와 이전 자동 실행 기록, 아래 정보와 각 명령의 출력(최대 6천 자, 오류 및 민감한 통계 포함 가능)을 '+serviceName()+'로 보냅니다. API 비용이 발생하며 기존 추정 결과가 바뀔 수 있습니다. 진행할까요?':'다음 정보를 '+serviceName()+'에 첨부할까요?')+'\n\n'+ctx.join('\n')))return
 $('last').checked=false;$('schema').checked=agent;stopped=false
 $('importDo').disabled=true;thread.hidden=false;document.querySelector('.intro').hidden=true
 bubble('user',t);ask.value='';$('send').disabled=$('resetChat').disabled=$('agent').disabled=true
 $('stop').hidden=!agent;$('stop').textContent='중지'
 const m={role:'user',content:t},history=[...messages.slice(-8).map(({role,content,evidence})=>({role,content:content+(agent&&evidence?'\n이전 실행 기록\n'+evidence:'')})),m]
 const explainOnly=notebook&&/설명해|사용법|사용 방법|무엇|뜻이|알려줘/.test(t)&&!/실행|그려|추정|분석(?:을|해|하|해줘|도|하고|한)|회귀분석|회귀식|계산|기초통계|상관계수|돌려|검정해/.test(t)
 if(explainOnly)history[history.length-1]={role:'user',content:t+'\nStataPilot Notebook은 앞서 실행한 블록의 단순 local과 global 값을 뒤 블록에 전달합니다. 표준 Stata의 기본 범위와 구분해 설명하세요. 실제 실행하지 않은 수치를 제시하지 마세요.'}
 if(notebook&&!explainOnly){
   history[history.length-1]={role:'user',content:t+'\n[Notebook 모드] 분석 요청은 반드시 run_stata를 호출해 직접 실행하세요. 이번 실행의 실제 출력만 근거로 종합한 한국어 Markdown 해석을 최종 답변에 작성하세요. 코드 블록, 제목, 서두 없이 주요 수치와 의미 및 한계를 간결하게 설명하세요. 상관관계나 회귀계수를 인과효과로 단정하지 마세요. 그래프는 이미지가 전송되지 않으니 필요한 통계도 구하세요.'}
 }
 let wait
 try{
 notebook?.agentStart()
 for(let i=0;i<=5;i++){
   wait=bubble('bot',steps.length?'실행 결과 검토 중…':'답변 작성 중…')
   const d=local?{command:target.code,style:local.style}:await request('chat',{agent:agent&&!explainOnly,scope,revision:state.revision,graph:target?.code,messages:history,context:ctx.join('\n'),steps})
   wait.remove()
   if(stopped)break
   if(!d){if($('toast').textContent.includes('401'))document.querySelector('.badge').textContent='API 인증 오류';throw Error($('toast').textContent)}
   if(d.answer){
     const evidence=steps.map(s=>s.command+'\n'+s.output.slice(0,1800)).join('\n')
     messages.push(m,{role:'assistant',content:d.answer,evidence})
     const wrote=notebook?.agentNote(d.answer)
     const inserted=!wrote&&window.book?.active&&!steps.length&&window.book.insertAnswer(d.answer,true)
     const reply=bubble('bot',d.answer)
     if(wrote||inserted)reply.append(el('div','✓ Markdown에 반영됨','recorded'))
     else{
       const put=el('button','Markdown에 넣기')
       put.onclick=()=>{
        if(!window.book.active)$('nbMode').click()
        if(window.book.insertAnswer(d.answer)){put.textContent='✓ Markdown에 반영됨';put.disabled=true}
       }
       reply.append(put)
     }
     thread.scrollTop=thread.scrollHeight;document.querySelector('.badge').textContent='연결됨'
     return
   }
   if(!agent||!d.command||i===5)throw Error('자동 분석 한도에 도달했습니다.')
   const editing=!!d.style
   const pos=editing?graphTarget(target.code):-1
   if(editing&&(pos<0||code.value!==originalSelection))throw Error('원래 명령을 특정할 수 없습니다. 편집기에서 수정할 그래프 한 줄 전체를 선택한 뒤 다시 요청하세요.')
   const card=bubble('bot',''),label=el('strong',(i+1)+'/5 · 명령 확인 중')
   card.append(label,el('pre',d.command));thread.scrollTop=thread.scrollHeight
   if(editing)code.readOnly=true
   notebook?.agentPending(d.command)
   const r=await request('agent_run',{agent:true,scope,revision:state.revision,code:d.command,style:d.style})
   code.readOnly=false
   let output
   if(!r){
     notebook?.discardPending()
     label.textContent=(i+1)+'/5 · 실행 차단'
     output='실행되지 않음: '+$('toast').textContent
     if(!/범위|변수|허용/.test(output))throw Error(output)
   }else{
     const item=r.item
     if(notebook)notebook.agentResult(r)
     else recordExecution(item,!editing)
     if(editing&&r.png){
       if(code.value!==originalSelection)throw Error('편집 내용이 변경되어 교체하지 않았습니다.')
       replaceGraph(target,pos,item)
       card.querySelector('pre').textContent=item.code
     }
     label.textContent=(i+1)+'/5 · '+(item.failed?'Stata 오류':'실행 완료')
     output=(item.failed?'오류\n':'')+item.text
     if(r.png){
       const graph=editing?target:{code:item.code}
       graph.png=r.png;if(!notebook){selectGraph(graph);showGraph(r.png,item.code)}
       const thumb=el('button','','graphThumb'),picture=new Image()
       picture.alt='그래프 다시 보기';picture.src='data:image/png;base64,'+r.png
       thumb.append(picture);thumb.onclick=()=>{selectGraph(graph);showGraph(graph.png,graph.code)};if(!notebook)card.append(thumb)
       if(editing)output+='\n그래프 수정 및 기존 Do-file 줄 교체 성공: '+item.code
       output+='\n그래프 생성 및 화면 표시 완료. 이미지 자체는 모델에 전송되지 않음.'
       thread.scrollTop=thread.scrollHeight
     }else if(r.graph_error){output+='\n'+r.graph_error;card.append(el('div',r.graph_error,'fail'))}
     if(!item.failed&&(!editing||r.png))card.append(el('div',notebook?'✓ Notebook 블록에 기록됨':editing?'✓ Do-file 기존 줄 수정됨':'✓ Do-file에 기록됨','recorded'))
   }
   const details=el('details','');details.append(el('summary','출력 확인'),el('pre',output.slice(0,6000)));card.append(details)
   if(local||editing&&r?.png){
     bubble('bot',r?.png?'그래프를 다시 그리고 기존 명령을 수정했습니다.':'수정에 실패해 편집기 원문을 유지했습니다. '+output.slice(0,250))
     return
   }
   steps.push({command:d.command,output:output.length>6000?output.slice(0,5960)+'\n[나머지 생략]':output})
   if(stopped)break
 }
 bubble('bot','중지했습니다. 이미 실행한 명령은 실행 기록에 남아 있습니다.')
 }catch(e){bubble('bot',e.message);if(!ask.value)ask.value=t}
 finally{notebook?.agentFinish();code.readOnly=false;$('importDo').disabled=false;wait?.remove();$('stop').hidden=true;$('send').disabled=$('resetChat').disabled=$('agent').disabled=false}
}
ask.onkeydown=e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing){e.preventDefault();$('send').click()}}

let preferences
function providerChanged(){
 $('sessionKey').value=''
 const id=$('provider').value
 $('keyStorageLabel').style.display=preferences.saved?'block':'none'
 $('keyStorage').value='session'
 $('keyStatus').textContent=preferences.temporary?.[id]?(preferences.saved?.[id]?'세션 키 사용 중 · 별도 저장 키 있음':'세션 키 사용 중'):preferences.saved?.[id]?'Windows 저장됨':preferences.ready[id]?'기존 키 설정됨':'키 미설정'
}
function listEditions(){
 const ids=preferences.folders[$('stataPath').value]||Object.values(preferences.folders).flat()
 for(const o of $('edition').options)o.disabled=o.value!=='auto'&&!ids.includes(o.value)
 if(!ids.includes($('edition').value))$('edition').value='auto'
}
$('preferences').onclick=async()=>{
 if(busy||$('resetChat').disabled||$('runBook').disabled&&$('rawMd').hidden)return toast('실행이 끝난 후 설정하세요.')
 preferences=await request('settings')
 if(!preferences)return
 $('prefsError').textContent=''
 $('provider').value=provider;providerChanged()
 $('activeStata').textContent=preferences.engine?preferences.engine+' · '+preferences.active:'연결되지 않음'
 const select=$('stataPath')
 select.replaceChildren(new Option('자동 감지',''))
 for(const f of Object.keys(preferences.folders))select.add(new Option(f,f))
 select.value=preferences.stata.folder
 $('edition').value=preferences.stata.edition;listEditions()
 $('prefs').showModal()
}
$('provider').onchange=providerChanged
$('stataPath').onchange=listEditions
$('prefsCancel').onclick=()=>$('prefs').close()
$('prefs').onclose=()=>{$('sessionKey').value=''}
$('browseStata').onclick=async()=>{
 const d=await request('stata_folder')
 if(!d){$('prefsError').textContent=$('toast').textContent;return}
 if(!d.folder)return
 if(!preferences.folders[d.folder])$('stataPath').add(new Option(d.folder,d.folder))
 preferences.folders[d.folder]=d.editions;$('stataPath').value=d.folder;listEditions()
}
$('prefsSave').onclick=async()=>{
 if(busy)return
 const next=$('provider').value
 const stata={folder:$('stataPath').value,edition:$('edition').value}
 const storage=$('keyStorage').value
 if(storage==='save'&&preferences.saved?.[next]&&($('sessionKey').value.trim()||preferences.temporary[next])&&!confirm('Windows에 저장한 키를 교체할까요?'))return
 if(storage==='forget'&&!confirm('선택한 서비스의 저장된 키와 세션 키를 삭제할까요?'))return
 const d=await request('configure',{provider:next,storage,key:$('sessionKey').value.trim(),stata})
 if(!d){$('prefsError').textContent=$('toast').textContent;return}
 if(provider!==next){provider=next;$('resetChat').click()}
 initAI(d.ready[provider])
 $('prefs').close()
 toast('설정을 적용했습니다. Stata 설치 변경은 다음 시작부터 적용됩니다.')
}

$('showNotice').onclick=()=>$('notice').showModal()
$('notice').onclose=()=>{try{sessionStorage.setItem('notice-seen','1')}catch{}}
try{if(!sessionStorage.getItem('notice-seen'))$('notice').showModal()}catch{}

// File commands always target the active editor, independently of report export settings.
window.addEventListener('DOMContentLoaded',()=>{
 const panel=$('filePanel'),toggle=$('fileToggle'),book=window.book
 const host=window.pilotDesktop&&window.chrome?.webview
 const legacyMd=$('mdSave').onclick
 let pending=null
 function menu(on){
  panel.hidden=!on;toggle.setAttribute('aria-expanded',String(on))
  panel.querySelector('[data-file="export"]').hidden=!book.active
  panel.querySelector('[data-file="exit"]').hidden=!host
 }
 function replace(isMd,text,file){
  if(isMd)book.replaceDocument(text,file)
  else{
   selectGraph(null);code.value=text;$('title').lastChild.textContent=file
   dirty=false;paint();code.focus();code.setSelectionRange(0,0);sync()
  }
 }
 function fileAction(action){
  menu(false)
  if(pending||document.querySelector('dialog[open]'))return
  if(busy||book.running||$('resetChat').disabled)return toast('실행이 끝난 후 다시 시도하세요.')
  const md=book.active,ext=md?'md':'do'
  if(action==='settings')return $('preferences').click()
  if(action==='data')return $('open').click()
  if(action==='export')return $('officeSave').click()
  if((action==='new'||(action==='open'&&host))&&(md?book.modified:dirty)
    &&!confirm('현재 문서를 교체할까요? 저장하지 않은 변경 사항은 사라집니다.'))return
  const saving=action==='save'||action==='as'
  const text=saving?(md?book.documentText():code.value):''
  if(host){
   pending={md,saving,action,text}
   host.postMessage(action+'\n'+ext+'\n'+text)
   return
  }
  if(action==='new')return replace(md,'','analysis.'+ext)
  if(action==='open')return $(md?'mdFile':'upload').click()
  if(!saving)return
  let name=md?book.fileName:$('title').textContent.trim()
  if(action==='as'){
   name=prompt('저장할 파일 이름',name)?.trim()
   if(!name)return
   if(!name.toLowerCase().endsWith('.'+ext))name+='.'+ext
  }
  const a=el('a','');a.href=URL.createObjectURL(new Blob([text],{type:'text/plain;charset=utf-8'}))
  a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),5000)
 }
 if(host){
  host.addEventListener('message',({data})=>{
   if(!pending)return
   const {md,saving,action,text}=pending;pending=null
   if(data.result==='error')return toast('파일 처리 실패 · 확장자, UTF-8 인코딩 및 폴더 권한을 확인하세요.')
   if(data.result!=='ok'||action==='exit')return
   if(!saving)return replace(md,data.text,data.name)
   if(text!==(md?book.documentText():code.value))return toast('이전 내용이 저장되었습니다. 변경 사항을 다시 저장하세요.')
   if(md)book.saved(data.name)
   else{dirty=false;$('title').lastChild.textContent=data.name}
   toast(data.name+' 저장 완료')
  })
  $('importDo').onclick=$('mdOpen').onclick=()=>fileAction('open')
  $('save').onclick=()=>fileAction('save')
  $('mdSave').onclick=()=>$('resultsOnly').checked?legacyMd():fileAction('save')
 }
 toggle.onclick=()=>menu(panel.hidden)
 panel.onclick=e=>{const b=e.target.closest('[data-file]');if(b)fileAction(b.dataset.file)}
 document.addEventListener('pointerdown',e=>{if(!$('fileMenu').contains(e.target))menu(false)})
 document.addEventListener('focusin',e=>{if(!$('fileMenu').contains(e.target))menu(false)})
 document.addEventListener('keydown',e=>{
  if(e.key==='Escape'&&!panel.hidden){menu(false);toggle.focus();return}
  if(!e.ctrlKey||e.altKey||e.isComposing||document.querySelector('dialog[open]'))return
  const action={n:'new',o:'open',s:e.shiftKey?'as':'save'}[e.key.toLowerCase()]
  if(action){e.preventDefault();if(!e.repeat)fileAction(action)}
 },true)
})
