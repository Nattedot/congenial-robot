// Zet het grote logo om naar webp en maakt het site-icoon en het deelplaatje. Nodig: playwright en ffmpeg.
const {chromium}=require('playwright'),fs=require('fs'),{execFileSync:x}=require('child_process'),p=require('path');
const m=p.join(__dirname,'../assets/merk/'),tmp=fs.mkdtempSync(require('os').tmpdir()+'/ry-'),font=fs.readFileSync(p.join(__dirname,'../fonts/marcellus-latin-400-normal.woff2')).toString('base64');
(async()=>{const b=await chromium.launch();
const shot=async(html,w,h,naam,bg)=>{const g=await b.newPage({viewport:{width:w,height:h}});await g.setContent(html);await g.evaluate(()=>document.fonts.ready);await g.screenshot({path:tmp+'/'+naam,omitBackground:!bg});await g.close()};
const groot=fs.readFileSync(m+'ry-groot-bron.svg','utf8'),klein=fs.readFileSync(m+'ry.svg','utf8');
const st='<style>body{margin:0;display:grid;place-items:center;align-content:center;height:100vh}svg{display:block;width:var(--w)}</style>';
await shot(st+'<body style="--w:1660px">'+groot,1660,870,'g.png');
await shot(st+'<body style="--w:164px;background:#17191c">'+klein,180,180,'i.png',1);
await shot(st+`<style>@font-face{font-family:M;src:url(data:font/woff2;base64,${font})}</style><body style="--w:620px;background:radial-gradient(closest-side,#34343a,#17191c)">`+groot+'<p style="font:52px M;color:#ece5d8;margin:44px 0 0">Oud beeld. Nieuw leven.</p>',1200,630,'d.png',1);
await b.close();
x('ffmpeg',['-v','error','-y','-i',tmp+'/g.png','-c:v','libwebp','-quality','86',m+'ry-groot.webp']);
fs.copyFileSync(tmp+'/i.png',m+'icoon.png');
x('ffmpeg',['-v','error','-y','-i',tmp+'/d.png','-q:v','3',m+'deel.jpg']);})();
