import fs from 'node:fs/promises';
import path from 'node:path';
import {pathToFileURL} from 'node:url';
import {createRequire} from 'node:module';
const require = createRequire(new URL('../tools/package.json', import.meta.url));
const {default: puppeteer} = await import(pathToFileURL(require.resolve('puppeteer-core')).href);

const source = path.resolve(process.argv[2]);
const data = JSON.parse(await fs.readFile(source, 'utf8'));
const out = path.dirname(source);
const browser = await puppeteer.launch({executablePath: data.browser, headless: true,
  args: ['--disable-background-networking', '--allow-file-access-from-files'],
  defaultViewport: {width: data.width, height: data.height, deviceScaleFactor: 1}});
try {
  const page = await browser.newPage();
  await page.setRequestInterception(true);
  page.on('request', request => /^(file:|data:|about:)/.test(request.url()) ? request.continue() : request.abort());
  const font = 'data:font/ttf;base64,' + (await fs.readFile(path.join(data.fonts, 'Inter[opsz,wght].ttf'))).toString('base64');
  for (let i = 0; i < data.scenes.length; i++) {
    const scene = data.scenes[i];
    const portrait = data.height > data.width;
    await page.setContent(`<style>
      @font-face{font-family:Inter;src:url('${font}')}*{box-sizing:border-box}body{margin:0;background:#080e1b;color:#eaf1ff;font-family:Inter,sans-serif}
      main{width:100vw;height:100vh;padding:6vh 7vw;background:radial-gradient(ellipse at 70% 30%,#142b49,transparent 65%)}
      .eyebrow{color:#7dd3fc;font-size:${data.width * .012}px;letter-spacing:.24em;margin-bottom:3vh}
      h1{font-size:${data.width * (portrait ? .048 : .032)}px;line-height:1.25;max-width:95%;margin:0 0 2vh;font-weight:650}
      .diagram{height:${portrait ? 43 : 52}vh;display:flex;align-items:center;justify-content:center;margin-top:${portrait ? 8 : 2}vh}
      svg{width:100%;height:100%;overflow:visible}text{font-family:Inter,sans-serif;fill:#eaf1ff}
      .note{font-size:${data.width * (portrait ? .017 : .009)}px;color:#8498b6;position:absolute;bottom:18%;left:7%;right:7%;line-height:1.6}
      .footer{position:absolute;bottom:6%;left:7%;right:7%;font-size:${data.width * .01}px;color:#6a819e;display:flex;justify-content:space-between}
      .line{height:3px;background:#223b56;margin-top:1vh}.line span{display:block;background:#38bdf8;height:100%}
    </style><main><div class="eyebrow">TECHMOTION STUDIO V2 / EXPLAINED</div><h1></h1><div class="diagram"></div>
    <p class="note">Simplified illustration. Shapes, values and connections are conceptual, not private model internals.</p>
    <div class="footer"><span>LOCAL DOCUMENTARY ENGINE</span><span>${String(i+1).padStart(2,'0')} / ${data.scenes.length}</span></div></main>`);
    await page.evaluate(({text, topic}) => {
      const t = text.toLowerCase();
      let kind = /incorrect|understand|patterns|influenced/.test(t) ? 'limits' :
        /probability|selected|next token|piece by piece|sequence|repeats/.test(t) ? 'generation' :
        /attention|relationships|context/.test(t) ? 'attention' :
        /numerical|representations|converted/.test(t) ? 'embedding' :
        /tokens|smaller units/.test(t) ? 'tokens' : /neural|transformer|layers|parameters/.test(t) ? 'layers' : 'overview';
      const titles = {limits:'Powerful predictions. Imperfect answers.',generation:'One token at a time.',
        attention:'Attention connects the context.',embedding:'Language becomes numbers.',tokens:'Breaking language into tokens.',
        layers:'Inside the Transformer concept.',overview:'From a question to a response.'};
      if (!/transformer|chatgpt|language model|neural network/i.test(topic)) kind = 'overview';
      document.querySelector('h1').textContent = kind === 'overview' ? text.slice(0, 110) : titles[kind];
      const box = (x,y,w,h,label,color='#38bdf8') => `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="14" fill="#11243a" stroke="${color}" stroke-width="2"/><text x="${x+w/2}" y="${y+h/2+7}" text-anchor="middle" font-size="22">${label}</text>`;
      const line = (x,y,a,b,color='#38bdf8',opacity=1) => `<line x1="${x}" y1="${y}" x2="${a}" y2="${b}" stroke="${color}" stroke-width="3" opacity="${opacity}"/>`;
      let svg = '';
      if (kind === 'tokens') {
        svg += box(160,30,680,80,'How does a model answer?');
        ['How','does','a','model','answer','?'].forEach((word,j) => {
          svg += line(500,110,80+j*165,280,'#38bdf8',.35);
          svg += box(15+j*165,280,140,70,word,j%2?'#a78bfa':'#38bdf8');
        });
        svg += '<text x="500" y="445" text-anchor="middle" font-size="24">Illustrative token boundaries</text>';
      } else if (kind === 'embedding') {
        svg += box(30,180,220,85,'TOKEN');
        svg += line(250,222,370,222);
        for(let row=0;row<5;row++) for(let col=0;col<7;col++) {
          svg += `<rect x="${390+col*73}" y="${65+row*70}" width="60" height="55" rx="8" fill="hsl(${195+((row*7+col)%5)*13} 65% ${25+(row+col)%4*10}%)"/>`;
        }
        svg += '<text x="650" y="465" text-anchor="middle" font-size="23">Numerical representation / illustrative values</text>';
      } else if (kind === 'attention' || kind === 'layers') {
        for(let col=0;col<4;col++) for(let row=0;row<5;row++) {
          if(col<3) for(let r=0;r<5;r++) svg += line(155+col*230,75+row*80,155+(col+1)*230,75+r*80,'#38bdf8',.13+(row===r?.45:0));
          svg += `<circle cx="${155+col*230}" cy="${75+row*80}" r="19" fill="${col%2?'#a78bfa':'#38bdf8'}"/>`;
        }
        ['INPUT','CONTEXT','LAYERS','OUTPUT'].forEach((label,j) => svg+=`<text x="${155+j*230}" y="510" text-anchor="middle" font-size="22">${label}</text>`);
      } else if (kind === 'generation') {
        ['token 1','token 2','token 3','next ...'].forEach((word,j) => {
          svg += box(20+j*250,80,210,90,word,j===3?'#a78bfa':'#38bdf8');
          if(j<3) svg += line(230+j*250,125,270+j*250,125);
        });
        [.7,.48,.27,.14].forEach((v,j) => svg+=`<rect x="${200+j*170}" y="${440-v*260}" width="95" height="${v*260}" rx="7" fill="${j?'#334f72':'#38bdf8'}"/>`);
        svg += '<text x="500" y="510" text-anchor="middle" font-size="22">Next-token scores / conceptual illustration</text>';
      } else if (kind === 'limits') {
        svg += box(30,120,440,210,'Learned patterns','#38bdf8');
        svg += box(530,120,440,210,'Check important claims','#fbbf24');
        svg += line(470,225,530,225,'#fbbf24');
        svg += '<text x="500" y="440" text-anchor="middle" font-size="28">A confident response can still be incorrect.</text>';
      } else {
        ['QUESTION','MODEL','RESPONSE'].forEach((label,j) => {
          svg+=box(20+j*340,170,280,150,label,j===1?'#a78bfa':'#38bdf8');
          if(j<2) svg+=line(300+j*340,245,360+j*340,245);
        });
      }
      document.querySelector('.diagram').innerHTML=`<svg viewBox="0 0 1000 580">${svg}</svg>`;
    }, {text: scene.text, topic:data.topic_text || ''});
    await page.evaluate(() => document.fonts.ready);
    await page.screenshot({path:path.join(out,`scene-${String(i).padStart(3,'0')}.png`)});
    console.log(`Scene ${i+1}/${data.scenes.length}`);
  }
} finally { await browser.close(); }
