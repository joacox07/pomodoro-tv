"""Check the presence selector and all seating orders in Chromium."""
import functools,http.server,threading
from pathlib import Path
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parents[1]
class Handler(http.server.SimpleHTTPRequestHandler):
 def log_message(self,*args):pass
with http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Handler,directory=root)) as server,sync_playwright() as pw:
 threading.Thread(target=server.serve_forever,daemon=True).start()
 browser=pw.chromium.launch(executable_path='/usr/bin/google-chrome')
 page=browser.new_page(viewport={'width':1280,'height':720})
 page.goto(f'http://127.0.0.1:{server.server_port}/index.html')
 page.locator('#openAttendance').click()
 children=page.locator('#attendanceOptions button')
 for name in ['Juanpe','Alvi','Chinchu']:
  children.get_by_text(name, exact=True).click()
 assert page.evaluate('PomodoroAttendance.selection()')==[7,2,4]
 juanpe=children.get_by_text('Juanpe', exact=True)
 juanpe.click();juanpe.click()
 assert page.evaluate('PomodoroAttendance.selection()')==[2,4,7]
 page.keyboard.press('ArrowLeft')
 page.keyboard.press('ArrowLeft')
 page.keyboard.press('ArrowLeft')
 page.keyboard.press('ArrowDown')
 assert page.locator('button:focus').get_attribute('aria-label')=='Panchi'
 page.keyboard.press('Enter')
 assert page.evaluate('PomodoroAttendance.selection()')==[2,4,7,8]
 page.keyboard.press('ArrowRight')
 assert page.locator('button:focus').get_attribute('aria-label')=='guidance'
 page.keyboard.press('Enter')
 assert page.evaluate('PomodoroAttendance.selection()')==[2,4,7,8,9]
 page.locator('#closeAttendance').click()
 page.reload()
 assert page.evaluate('PomodoroAttendance.selection()')==[2,4,7,8,9]
 page.locator('#openHistory').click()
 page.get_by_role('button',name='guidance',exact=True).click()
 assert 'guidance' in page.locator('#studySummary').inner_text()
 page.locator('#closeHistory').click()
 result=page.evaluate('''async()=>{
  for(const src of ['presentes','mesa-presentes','oracion']){
   const a=new Image();a.src='assets/sprites/'+src+'.png';await a.decode();
  }
  let total=0,issues=[];
  function check(roster){
    const area=roster.length<4?{x:640,width:640,baseline:452,active:true,side:0}:undefined;
    const ctx={calls:[],save(){},restore(){},fillRect(){},drawImage(img,...args){this.calls.push([img.src,...args]);}};
    if(!PomodoroAttendance.paint(ctx,roster,{side:0,elapsed:2},area))throw Error('sprites not ready');
    const people=ctx.calls.filter(v=>v[0].endsWith('/presentes.png'));
    const props=ctx.calls.filter(v=>v[0].endsWith('/mesa-presentes.png')&&v[2]===32);
    const ids=people.map(v=>v[1]/96);
    if(ids.join()!==roster.join()||people.some((v,i)=>i&&v[5]<=people[i-1][5]))issues.push({roster,kind:'order'});
    if(props.length!==(roster.includes(2)?1:0)||props.some(v=>v[1]!==0))issues.push({roster,kind:'props'});
    const table=ctx.calls.filter(v=>v[0].endsWith('/mesa-presentes.png')&&v[2]===0);
    const bounds=[area?640:0,1280];
    if(table.some(v=>v[5]<bounds[0]||v[5]+v[7]>bounds[1]))issues.push({roster,kind:'bounds'});
    if(props.length){
      const mate=people.find(v=>v[1]/96===2), thermos=props[0];
      const visibleBodyLeft=mate[5]+5*mate[7]/96;
      if(thermos[5]>=visibleBodyLeft||visibleBodyLeft-(thermos[5]+thermos[7])>4||
         Math.abs(thermos[6]+thermos[8]-((area?452:466)-1))>1)issues.push({roster,kind:'anchor'});
    }
    total++;
  }
  function visit(roster){
    if(roster.length)check(roster);
    for(let i=0;i<9;i++)if(!roster.includes(i))visit([...roster,i]);
  }
  visit([]);
  const fullRoster=PomodoroAttendance.labels.map((_,id)=>id);
  check([9]);
  check([9,2,7]);
  fullRoster.forEach((_,i)=>check([...fullRoster.slice(i),...fullRoster.slice(0,i)]));
  const prayers=[];
  PomodoroAttendance.paintPrayer({save(){},restore(){},drawImage(...args){prayers.push(args);}},fullRoster);
  if(prayers.length!==10||prayers.some((args,id)=>args[1]!==id*96||args[5]<0||args[5]+args[7]>1280)){
    issues.push({kind:'prayer roster bounds'});
  }
  return {total,issues:issues.slice(0,8)};
 }''')
 assert result=={'total':986421,'issues':[]},result
 print('Presentes, historial y rosario: OK. Probadas 986.421 combinaciones de asientos.')
 browser.close()
