"""Run the deployed raid controls against local fixtures, never contact Discord or Supabase."""
from pathlib import Path
import shutil
import subprocess
import tempfile

html = Path("index.html").read_text(encoding="utf-8")
css = html.split("<style>", 1)[1].split("</style>", 1)[0]
markup = html[html.index('<section class="view" id="raidView"'):html.index('<section id="itemView"')]
logic = html[html.index("function rmCodeValue("):html.index("function navigationViewFromUrl()")]
esc = next(line for line in html.splitlines() if line.startswith("const esc = "))
fixture = """
const $=id=>document.getElementById(id);
const id="998707032230203474",link="https://discord.com/channels/"+[id,id,id].join('/');
const loadNormalizedModel=async()=>({items:[{itemId:'647',name:'Test Gear',quality:4,tooltip:{itemId:647}}]});
let resItems=[];
let saved=null,accountUser={id:'fixture'},accountReloading=false;
const accountDeadline=p=>p;
const accountClient={rpc:async(name,args)=>{
 if(name==='raid_reservations'){
  if(args.p_action==='add')resItems=[{item:647,mine:true,count:1,hr:false}];
  if(args.p_action==='remove')resItems=[];
  return {data:{version:1,signupRevision:1,phase:'open',eligible:true,items:resItems,limit:1}};
 }
 if(name==='raid_by_code')return {data:saved};
 if(name==='raid_roster')return {data:[{id:'p',revision:1,attendance:'yes',placement:'open',spec:'frost-mage',character_name:'<Test>'}]};
 if(name==='raid_my_signup')return {data:args.p_name?{character_name:args.p_name,spec:args.p_spec,attendance:args.p_attendance,revision:1,placement:'open'}:null};
 throw Error(name);
},from:()=>({
 insert:async v=>{saved={...v,code:'ABCD12345678',revision:1};return {error:null}},
 select:()=>({order:async()=>({data:saved?[saved]:[]})})
})};
const fetch=async()=>({ok:true,text:async()=>JSON.stringify({id,serverId:id,channelId:id,title:'Hyjal',startTime:1800000000,signUps:[{name:'<Danny>',className:'Druid',status:'queued'}]})});
"""
checks = """
(async()=>{
 function check(v,msg){if(!v)throw Error(msg)}
 try{
  $('raidView').classList.add('active');
  $('rmDiscord').value=link;
  await rmImport(false);
  check($('rmPreview').textContent.includes('<Danny>'),'preview');
  $('rmApply').click();
  check($('rmTitle').value==='Hyjal','apply');
  await $('rmForm').onsubmit({preventDefault(){}});
  check($('rmList').textContent.includes('Privater Entwurf'),'save');
  check(!$('rmList').querySelector('[data-rm=link]'),'draft sharing');
  saved.published=true;await rmList();
  check($('rmList').querySelector('[data-rm=link]'),'published sharing');
  $('rmCode').value=saved.code;await rmLookup();
  check($('rmGuest').querySelector('a').href===link,'Discord link');
  check(!$('rmGuest').querySelector('button'),'guest actions');
  saved.web_signup=true;await rmList();
  await rmRoster(saved,$('rmList').querySelector('article'));
  check($('rmList').innerText.includes('<Test>'),'roster');
  accountUser=null;
  await rmLookup();
  $('rmChar').value='Test Mage';$('rmClass').value='mage';$('rmClass').onchange();$('rmSpec').value='frost-mage';
  await $('rmJoin').querySelector('form').onsubmit({preventDefault(){}});
  check($('rmJoinNote').textContent.includes('gespeichert')&&!$('rmPrivate').hidden,'guest signup');
  check(!$('rmJoin').innerHTML.includes(rmKeys.get(saved.code)),'guest key');
  const box=$('rmPublicRes');
  await rmReservePanel(box,saved.code,false);
  const tick=()=>new Promise(ok=>setTimeout(ok,10));
  box.querySelector('[data-reserve=add]').click();await tick();
  check(box.textContent.includes('Meine SR · 1 / 1'),'reserve');
  box.querySelector('[data-reserve=remove]').click();await tick();
  check(box.textContent.includes('Meine SR · 0 / 1'),'withdraw');
  check($('raidView').clientWidth>0&&$('raidView').scrollWidth<=$('raidView').clientWidth+1,'layout');
  $('rmClear').click();check(!$('rmPreview').textContent,'clear');
  document.body.dataset.result='pass';
 }catch(e){document.body.dataset.result=String(e)}
})();
"""
chrome = shutil.which("google-chrome") or shutil.which("chromium")
with tempfile.TemporaryDirectory() as tmp:
    page = Path(tmp) / "raid.html"
    page.write_text('<!doctype html><meta charset="utf-8"><style>'+css+'</style><body>'+markup+
                    '<script>'+esc+fixture+logic+checks+'</script></body>',encoding="utf-8")
    for width in (380, 1280):
        run = subprocess.run([chrome, "--headless", "--disable-gpu", "--no-sandbox",
                              f"--user-data-dir={tmp}/profile{width}", f"--window-size={width},950",
                              "--virtual-time-budget=2000", "--dump-dom", page.as_uri()],
                             capture_output=True, text=True, timeout=30)
        if '<body data-result="pass">' not in run.stdout:
            raise RuntimeError(str(width)+" "+run.stdout.partition("<body")[2][:120]+run.stderr[-240:])
        print("Raid Manager checks passed",width)
