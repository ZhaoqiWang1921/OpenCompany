'use strict';
// The scene is a projection of the roster. No timers, simulated jobs or network calls.
const PixelOffice = (() => {
  const ink='#151828', wood='#84535b', cream='#e6ced1', white='#e6e8f7';
  const uniforms={
    ops:['#4fb9a2','#236975'], product:['#ffb44e','#cf6041'], marketing:['#ef8b96','#a94e72'],
    qa:['#87b5ff','#486cba'], design:['#bea0ef','#775aaa'], engineering:['#7cd4ea','#4385af'],
    legal:['#7f89b7','#454b74'], data:['#b3d969','#508a60'], hr:['#ffa477','#c46a43'],
    finance:['#85d393','#388576']
  };
  const rect=(x,y,w,h,c)=>`<rect x="${x}" y="${y}" width="${w}" height="${h}" fill="${c}"/>`;
  const group=(x,y,s)=>`<g transform="translate(${x} ${y})">${s}</g>`;
  const repeat=(n,fn)=>Array.from({length:n},(_,i)=>fn(i)).join('');
  const esc=s=>String(s).replace(/[&<>]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;'}[c]));
  // Pixel art is drawn at integer coordinates. Each horizontal run is a single path segment.
  function sprite(lines, palette) {
    const parts={};
    lines.forEach((line,y)=>{
      for(const {0:run,index:x} of line.matchAll(/(.)\1*/g)){
        const color=palette[run[0]];
        if(color)parts[color]=(parts[color]||'')+`M${x} ${y}h${run.length}v1H${x}Z`;
      }
    });
    return Object.entries(parts).map(([c,d])=>`<path fill="${c}" d="${d}"/>`).join('');
  }
  function plant(x,y) {
    return group(x,y,sprite([
      '.....gg....','..ll.ggg...','..gll.gg.gg','...gggg.llg','.gg..gglg..',
      '.llgggg..gg','...ggggglg.','.....gg....','..ccccccc..','..wwwwooo..',
      '...wwwoo...','...ooooo...'
    ],{l:'#81ce8e',g:'#296458',c:cream,w:'#e69257',o:'#b25640'}));
  }
  function windowPane(x,w,seed) {
    const frame='#202538';
    let s=rect(-3,-3,w+6,44,frame)+rect(-2,-2,w+4,41,'#50516e')+rect(0,0,w,37,'#202754');
    s+=rect(0,7,w,30,'#2c3674')+rect(0,13,w,24,'#3e478c')+
       rect(0,19,w,18,'#5c59a0')+rect(0,23,w,14,'#8a699f');
    s+=repeat(13,j=>rect((j*19+seed*5)%w,(j*7+seed*3)%18,1,1,j%3?'#838ac9':'#e6eaff'));
    if(!seed)s+=group(6,2,sprite([
      '...www...','..ww.....','.ww......','.ww......',
      '.www....w','..wwwwww.','...wwww..'
    ],{w:'#ffe4ae'}));
    // Two layers of skyline, with scattered lit windows.
    for(let i=0;i<w-8;i+=9){
      const top=15+((i*7+seed*5)%12);
      s+=rect(i,top,9,37-top,'#303562')+rect(i+1,top-2,4,2,'#303562');
      if(top<18)s+=rect(i+2,top-6,1,5,frame)+rect(i+2,top-6,1,1,'#ff8f87');
      for(let j=0;j<4;j++){
        const k=(j*5+i+seed*4)%7;
        s+=rect(i+1+(k%3)*2,top+2+j*2,1,1,k<3?'#ffd688':'#7289cd');
      }
    }
    for(let i=0;i<w-6;i+=6){
      const top=26+(i*3+seed*5)%7;
      s+=rect(i,top,6,37-top,'#1a2246')+rect(i+1,top+2,2,1,i%4?'#f9a775':'#9c93ff');
    }
    for(let j=1;j<3;j++){
      const x=Math.floor(w*j/3);
      s+=rect(x-1,0,3,37,frame)+rect(x+1,0,1,37,'#515986');
    }
    s+=rect(0,5,w,2,frame)+rect(-5,38,w+10,2,'#69678a')+rect(-5,40,w+10,2,frame);
    return group(x,7,s);
  }
  function room(w,h=96) {
    let s=rect(0,0,w,58,'#37384c')+rect(0,0,w,4,'#262739')+rect(0,49,w,5,'#292a40')+
      rect(0,54,w,3,'#191b2d')+rect(0,57,w,h-51,'#413849');
    for(let i=0;i<Math.ceil((h-51)/8);i++){
      const y=57+8*i;
      s+=rect(0,y,w,1,'#312b3d');
      for(let x=-(i%3)*16;x<w;x+=48){
        s+=rect(x,y,1,8,'#322d40')+rect(x+5,y+3,13,1,'#514453')+rect(x+31,y+5,9,1,'#473c50');
      }
    }
    const panes=Math.max(2,Math.round((w-90)/87)), span=Math.floor((w-82)/panes);
    for(let j=0;j<panes;j++){
      const x=48+span*j;
      s+=windowPane(x,span-14,j);
      s+=`<path fill="#8e9cff" opacity=".09" d="M${x} 58h${span-15}l-32 43h-${span-15}Z"/>`;
      if(j%2===0)s+=plant(x+span-30,33);
    }
    // Warm pendant lights between the windows.
    for(let j=1;j<panes;j++){
      const x=41+span*j;
      s+='<g fill="#ffbb70"><path opacity=".07" d="M'+(x-5)+' 18h10l24 54h-58Z"/>'+
        '<path opacity=".07" d="M'+(x-5)+' 18h10l10 41h-30Z"/></g>';
      s+=rect(x-1,0,2,12,ink)+rect(x-4,11,8,4,'#22787d')+rect(x-7,14,14,3,ink)+
        rect(x-6,15,12,2,'#28887a')+rect(x-5,17,10,2,'#fff5ae')+rect(x-2,19,4,1,white);
    }
    // Bookcase, files, wall clock and noticeboard.
    s+=rect(6,21,29,43,'#19192a')+rect(8,23,25,38,'#352738')+rect(5,20,31,2,'#9d6162');
    for(let j=0;j<3;j++){
      const y=34+j*13;
      for(let i=0;i<6;i++){
        const h=7+(i*3+j*7)%4, x=9+i*4;
        s+=rect(x,y-h,3,h,['#f28c63',cream,'#8bafdc','#62bb9b','#efc765'][(i+j*2)%5])+rect(x,y-3,3,1,'#ffdf9e');
      }
      s+=rect(7,y,27,2,'#855560');
    }
    s+=plant(10,8)+rect(22,17,10,3,'#407d82')+rect(23,14,8,3,cream);
    s+=group(w-29,5,sprite(['...xxxxx...','.xxxxxxxxx.','.xwwwwwwwx.','xxwwwxwwwxx','xxwwwxwwwxx','xxwwwxxxwxx','xxwwwwwwwxx','xxwwwwwwwxx','.xwwwwwwwx.','.xxxxxxxxx.','...xxxxx...'],{x:ink,w:white}));
    s+=rect(w-37,21,31,25,'#191928')+rect(w-35,23,27,21,'#79545b')+rect(w-37,21,31,2,'#b87c67');
    for(let i=0;i<3;i++){
      const x=w-33+8*i, y=26+i%2*7;
      s+=rect(x,y,7,9,[white,'#ffdf77','#9cdfce'][i])+rect(x+3,y,1,2,'#bb4d3e')+rect(x+1,y+4,4,1,'#ae9c81');
    }
    s+=rect(w-39,55,33,14,'#764952')+rect(w-40,52,34,4,'#d89570')+rect(w-38,54,31,1,'#442c41');
    s+=plant(w-34,40)+rect(w-20,47,11,5,'#427971')+rect(w-19,48,9,2,white);
    return s;
  }

  // Reuse the same faces on the floor and on decision cards.
  function face(department,i) {
    const [light,dark]=uniforms[department]||uniforms.ops;
    let head=sprite([
      '....xxxxxxxxxxxx....','..xxwwwwwwwwwwwwxx..','.xwwwwwwwwwwwwwwwwx.',
      '.xwccccccccccccccwx.','xwcxxxxxxxxxxxxxxcwx','xwcxbbbbbbbbbbbbxcwx',
      'xdxxbbbbbbbbbbbbxxdx','xdxxbbbbbbbbbbbbxxdx','xdxxbbbbbbbbbbbbxxdx',
      'xdxxbbbbbbbbbbbbxxdx','xdxxbbbbbbbbbbbbxxdx','xdxxbbbbbbbbbbbbxxdx',
      'xwcxbbbbbbbbbbbbxcwx','.xwcxxxxxxxxxxxxcwx.','.xdccccccccccccccdx.',
      '..xxddddddddddddxx..','....xxxxxxxxxxxx....'
    ],{x:ink,w:white,c:light,b:'#101423',d:dark});
    head+='<g class="oc-eyes">'+rect(8,7,2,4,'#acffce')+rect(14,7,2,4,'#acffce')+'</g>';
    head+=rect(5,11,2,1,'#ffac89')+rect(11,11,2,1,'#b9ffe0');
    if(i%4===0)head+=rect(5,-4,2,5,ink)+rect(4,-6,4,4,dark)+rect(5,-6,2,2,light);
    if(i%4===1)head+=group(0,-3,sprite(['xx..............xx','xcxx..........xxcx','xcccxx......xxcccx','xdccccxxxxxxccccdx','xxxxccccccccccxxxx'],{x:ink,c:light,d:dark}));
    if(i%4===2)head+=rect(1,-1,14,2,ink)+rect(-1,1,3,11,ink)+rect(-3,6,5,7,ink)+rect(-2,7,4,5,light)+rect(17,6,3,6,dark);
    if(i%4===3)head+=rect(6,0,7,2,ink)+rect(8,-2,3,2,ink)+rect(4,-4,5,3,'#339260')+rect(10,-5,5,4,'#68a840')+rect(11,-5,4,2,'#c1ed65');
    return head;
  }
  function avatar(department,i) {
    return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="-4 -7 28 27" width="40" height="40" shape-rendering="crispEdges" aria-hidden="true">'+face(department,i)+'</svg>';
  }

  function desk(a,i) {
    const [light,dark]=uniforms[a.department]||uniforms.ops;
    const active=['working','review'].includes(a.activity);
    let s=rect(-24,86,50,4,'#251f37')+rect(-18,90,29,2,'#312840');
    // Chair and wheels.
    s+=rect(-11,51,14,26,ink)+rect(-10,52,12,23,dark)+rect(-16,55,5,16,ink)+rect(-15,56,4,13,light);
    s+=rect(-13,78,4,7,ink)+rect(-18,84,14,3,ink);
    s+=rect(-14,57,15,13,ink)+rect(-13,58,13,10,light)+rect(-6,58,4,8,white)+group(-17,41,face(a.department,i));
    // Keyboard, monitor, mug and desk rim.
    s+=rect(-21,69,44,18,ink)+rect(-19,71,40,15,wood)+rect(-16,76,33,12,'#4f374a');
    s+=rect(-21,78,3,11,ink)+rect(20,78,3,11,ink)+rect(-23,65,48,9,ink)+rect(-22,66,46,5,'#ffbe7f')+rect(-22,71,46,2,'#ae6451');
    s+=rect(-9,67,15,3,'#536275')+rect(-8,67,13,1,white);
    s+='<g'+(active?' class="oc-typing"':'')+'>'+rect(-10,63,7,5,ink)+rect(-9,64,5,3,cream)+rect(-1,63,6,4,ink)+rect(0,64,4,2,cream)+'</g>';
    s+=rect(10,62,4,6,ink)+rect(6,67,12,2,ink)+rect(4,49,18,15,ink)+rect(5,50,16,12,'#596281')+rect(6,51,14,10,'#1a2242');
    for(let j=0;j<3;j++)s+=rect(8,53+j*3,[7,10,5][j],1,active?['#a3ffbf','#ffde80','#eea4a9'][j]:'#677da0');
    s+=rect(-21,60,6,7,ink)+rect(-20,61,4,5,cream)+rect(-22,62,2,3,cream)+rect(-20,61,4,1,wood);
    if(i%2)s+=plant(16,57);
    s+=rect(-15,77,30,6,dark)+rect(-15,77,30,1,light)+rect(-4,79,8,2,cream);
    if(!a.request && a.activity!=='idle'){
      const c=({approval:'#ffc346',failed:'#ff8069',review:'#a3d6ff',working:'#aaf9cb',done:'#b8ee83'})[a.activity]||cream;
      let bubble=rect(-10,1,20,14,ink)+rect(-8,-1,16,18,ink)+rect(-4,17,4,3,ink)+rect(-9,2,18,12,c)+rect(-7,0,14,16,c)+rect(-3,15,2,3,c);
      const symbol={
        approval:['xxxxxxxxxxxxx','xwwwwwwwwwwwx','xxxwwwwwwwxxx','xwwxxwwwxxwwx','xwwwwxxxwwwwx','xwwwwwwwwwwwx','xwwwwwwwwwwwx','xwwwwwwwwwwwx','xxxxxxxxxxxxx'],
        working:['.............','.............','.............','.xx..xx..xx..','.xx..xx..xx..','.............'],
        review:['..xxxxx..','.xx...xx.','.x.....x.','.x.....x.','.x.....x.','.xx...xx.','..xxxxx..','......xx.','.......xx'],
        done:['.........xx','........xxx','.......xxx.','xx....xxx..','xxx..xxx...','.xxxxxx....','..xxxx.....','...xx......'],
        failed:['xxx','xxx','xxx','xxx','xxx','...','xxx','xxx']
      }[a.activity];
      bubble+=group(-Math.floor(symbol[0].length/2),4,sprite(symbol,{x:ink,w:white}));
      s+='<g class="oc-signal">'+group(4,15,bubble)+'</g>';
    }
    return '<g><title>'+esc(a.name)+'</title>'+s+'</g>';
  }
  function layout(count,minWidth=312) {
    const w=Math.max(minWidth,84+count*55);
    const dx=(w-80)/Math.max(1,count);
    return {w,dx,center:i=>Math.round(40+(i+.5)*dx)};
  }
  function svg(people,minWidth=312) {
    const {w,center}=layout(people.length,minWidth);
    return svgFrame(w,96,room(w)+people.map((a,i)=>group(center(i),0,desk(a,i))).join(''));
  }
  // All coordinates are in the same pixel grid as the room and desk sprites.
  // The HTML controls use this exact layout, including the centered last row.
  function floor(people, compact) {
    const cols=compact?2:Math.max(3,Math.ceil(people.length/2));
    const stride=compact?105:100, w=compact?224:Math.max(390,cols*99+48);
    const rows=Math.max(1,Math.ceil(people.length/cols)), h=rows*stride+17;
    const dx=Math.floor((w-(compact?30:60))/cols);
    const spots=people.map((a,i)=>{
      const r=Math.floor(i/cols), count=Math.min(cols,people.length-r*cols);
      return {x:Math.round(w/2+dx*(i%cols-(count-1)/2)), y:5+r*stride};
    });
    let scene=room(w,h);
    // Side cabinets with pulls, trailing plants and stacked folders.
    for(let r=1;r<rows;r++){
      const y=r*stride+32;
      for(const x of [6,w-29]){
        scene+=rect(x,y,23,26,'#2c2537')+rect(x,y,22,23,ink)+rect(x+1,y+1,20,21,'#485575');
        for(let k=0;k<2;k++)scene+=rect(x+2,y+4+8*k,18,7,'#637194')+rect(x+8,y+6+8*k,6,2,'#222f4a');
        scene+=rect(x-1,y-2,24,5,ink)+rect(x,y-1,22,3,'#c68a71');
        scene+=x===6?plant(x+2,y-14)+rect(x+13,y-5,8,3,cream):
          rect(x+3,y-5,15,3,'#217e78')+rect(x+4,y-8,15,3,cream)+rect(x+2,y-10,14,2,'#d06a53');
      }
    }
    spots.forEach(({x,y},i)=>{
      const a=people[i], [light,dark]=uniforms[a.department]||uniforms.ops;
      scene+=group(x,y,'<g opacity=".58">'+rect(-34,70,68,26,'#2c2332')+rect(-34,69,68,25,dark)+
        rect(-33,70,66,23,light)+rect(-31,72,62,19,dark)+rect(-30,73,60,17,light)+
        repeat(7,j=>rect(-36,71+j*3,2,2,cream)+rect(34,71+j*3,2,2,cream))+'</g>'+
        desk(a,i));
    });
    return {w,h,dx,spots,markup:svgFrame(w,h,scene)};
  }
  function svgFrame(w,h,scene) {
    return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${w} ${h}" width="${w}" height="${h}" shape-rendering="crispEdges" aria-hidden="true">
      <style>
      @media (prefers-reduced-motion: no-preference) {
        .oc-signal{animation:oc-float 1.7s steps(2) infinite alternate}
        .oc-eyes{animation:oc-blink 5s steps(1) infinite}
        .oc-typing{animation:oc-type .3s steps(2) infinite alternate}
      }
      @keyframes oc-float{to{transform:translateY(-2px)}}
      @keyframes oc-blink{97%{opacity:0}}
      @keyframes oc-type{to{transform:translateY(-2px)}}
      </style>`+scene+'</svg>';
  }
  function example(step=0,hire=false,width=390) {
    const roles=['ops','legal','product','design','engineering','qa','marketing'];
    if(hire)roles.push('qa');
    return svg(roles.map((department,i)=>({department,name:department,
      activity:step===6?'done':i===[0,2,3,2,5,2][step]?'approval':'idle'})),width);
  }
  // Only fixed strings and markup are used for the sample paper mockups.
  function notebook(photo,zh=true) {
    return '<div class="notebook'+(photo?' with-photo':'')+'"><b>'+
      (zh?'星期五　·　小雨':'FRI　·　RAIN')+'</b>'+
      (photo?'<span class="ticket">'+(zh?'夜场　19:30':'SHOW　19:30')+'</span>':'')+
      '<span>'+(zh?'烤栗子摊又回来了。':'The chestnut cart is back.')+'</span></div>';
  }
  return {layout,svg,floor,example,avatar,notebook};
})();
if(typeof module==='object')module.exports=PixelOffice;
