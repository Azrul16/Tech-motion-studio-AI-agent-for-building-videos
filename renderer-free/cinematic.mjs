import * as THREE from '../tools/node_modules/three/build/three.module.js';

// A single shared renderer prevents one WebGL context per shot from exhausting the GPU.
let renderer;
export function mount(canvas, {kind, duration, start, variant=0, width, height, light=false,
  pattern='flow',layout='hero-center',camera:cameraMove='dolly-in',seed=0}) {
  if (!renderer) {
    renderer = new THREE.WebGLRenderer({antialias:true, alpha:true, preserveDrawingBuffer:true});
    renderer.setPixelRatio(1);
    renderer.setSize(width,height);
    renderer.setClearColor(0x080b13,0);
    renderer.outputColorSpace = THREE.SRGBColorSpace;
  }
  const scene = new THREE.Scene();
  scene.fog = new THREE.FogExp2(light?0xf3f4f7:0x080b13,.028);
  const camera = new THREE.PerspectiveCamera(43+(seed%6)*2,width/height,.1,150);
  const group = new THREE.Group();scene.add(group);
  scene.add(new THREE.HemisphereLight(0xffffff,light?0xc5cedc:0x080b13,2.1));
  const key = new THREE.DirectionalLight(0xfff0d8,4);key.position.set(3,7,8);scene.add(key);
  const rim = new THREE.PointLight(0x8871ff,75,40);rim.position.set(-5,2,-2);scene.add(rim);
  const materials = (light?[0xf7f8fb,0x0055ff,0xdce4ec]:[0xb9ff66,0x8e7bff,0x59cfff]).map(c=>new THREE.MeshStandardMaterial({color:c,metalness:light?.18:.5,roughness:light?.5:.35,emissive:c,emissiveIntensity:light?.015:.1}));
  const pieces=[],edges=[];
  if(kind==='network') {
    const positions=[];
    const count=20+(variant%4), phase=(seed%23)/23*Math.PI;
    for(let i=0;i<count;i++) {
      const layer=Math.floor(i/5),row=i%5,angle=i/count*Math.PI*2+phase;
      let p=new THREE.Vector3((row-2)*1.15,Math.sin(row*1.7+layer)*.7,-layer*3);
      if(pattern==='radial')p=new THREE.Vector3(Math.cos(angle)*3.2,Math.sin(angle)*2.1,-i/count*12);
      if(pattern==='hub'||pattern==='attention-focus')p=i===0?new THREE.Vector3(0,0,-6):new THREE.Vector3(Math.cos(angle)*3.5,Math.sin(angle)*2.4,-6+Math.sin(i*1.3)*2);
      if(pattern==='mesh')p=new THREE.Vector3(Math.sin(i*2.1+phase)*3,Math.cos(i*1.7)*2,-i/count*12);
      if(pattern==='hierarchy'){const level=Math.floor(Math.log2(i+1));p=new THREE.Vector3(((i+1-2**level)/(2**level)-.5)*(2+level),Math.cos(i)*.5,-level*3);}
      positions.push(p);
      const node=new THREE.Mesh(variant%2?new THREE.SphereGeometry(i===0?.25:.16,12,8):new THREE.IcosahedronGeometry(i===0?.27:.18,1),materials[i===0?1:(i%3===0?2:0)]);node.position.copy(p);group.add(node);pieces.push(node);
    }
    for(let i=0;i<count;i++)for(let j=i+1;j<count;j++){
      const link=(pattern==='flow'&&Math.floor(j/5)===Math.floor(i/5)+1)||
        ((pattern==='hub'||pattern==='attention-focus')&&i===0)||
        (pattern==='radial'&&(j===i+1||(i===0&&j===count-1)))||
        (pattern==='mesh'&&(i+j+seed)%5===0)||
        (pattern==='hierarchy'&&i===Math.floor((j-1)/2));
      if(link)edges.push([positions[i],positions[j]]);
    }
    const points=edges.flat();
    const lines=new THREE.LineSegments(new THREE.BufferGeometry().setFromPoints(points),new THREE.LineBasicMaterial({color:light?0x0055ff:0x8277e8,transparent:true,opacity:light?.35:.28}));group.add(lines);
    for(let i=0;i<18;i++) {
      const packet = new THREE.Mesh(new THREE.SphereGeometry(.06,6,4),new THREE.MeshBasicMaterial({color:light?0xff5500:0xf0ffc7}));
      packet.userData.packet=i;group.add(packet);pieces.push(packet);
    }
  } else {
    const count=5+variant%4;
    for(let layer=0;layer<count;layer++) {
      const small=pattern==='radial-assembly'||pattern==='isometric-grid';
      let geometry=new THREE.BoxGeometry(small?1.6:5,.15,small?1.8:3.3);
      if(pattern==='cutaway-core'){
        const shape=new THREE.Shape();shape.moveTo(-2.5,-1.65);shape.lineTo(2.5,-1.65);shape.lineTo(2.5,1.65);shape.lineTo(-2.5,1.65);shape.closePath();
        const hole=new THREE.Path();hole.moveTo(-1.6,-.9);hole.lineTo(-1.6,.9);hole.lineTo(1.6,.9);hole.lineTo(1.6,-.9);hole.closePath();shape.holes.push(hole);
        geometry=new THREE.ExtrudeGeometry(shape,{depth:.12,bevelEnabled:true,bevelSize:.03,bevelThickness:.025,bevelSegments:1});geometry.rotateX(-Math.PI/2);
      }
      const slab=new THREE.Mesh(geometry,materials[layer===variant%count?1:(layer%2?2:0)]);
      const base=new THREE.Vector3(0,(layer-(count-1)/2)*.55,0);
      if(pattern==='staggered-cascade')base.x=(layer-(count-1)/2)*.7;
      if(pattern==='radial-assembly')base.set(Math.cos(layer/count*Math.PI*2)*3,0,Math.sin(layer/count*Math.PI*2)*3);
      if(pattern==='isometric-grid')base.set((layer%3-1)*2.1,(layer%2)*.35,(Math.floor(layer/3)-1)*2.1);
      if(pattern==='stack-transit')base.set(Math.sin(layer)*.5,layer*.16,(layer-(count-1)/2)*1.5);
      slab.userData={layer,base};slab.position.copy(base);group.add(slab);pieces.push(slab);
      const edge=new THREE.LineSegments(new THREE.EdgesGeometry(slab.geometry),new THREE.LineBasicMaterial({color:light?0x8c9daf:0xffffff,transparent:true,opacity:.3}));slab.add(edge);
      for(let i=0;i<(small?2:6);i++) {
        const chip=new THREE.Mesh(new THREE.BoxGeometry(.3,.1,.3),materials[(i+1)%3]);chip.position.set(small?(i-.5)*.6:(i%3-1)*1.4,.12,small?0:(Math.floor(i/3)-.5)*1.6);slab.add(chip);
      }
    }
  }
  const stars=[];
  for(let i=0;i<180;i++) stars.push(Math.sin(i*127.1)*23,Math.cos(i*311.7)*15,-i/4);
  const geometry=new THREE.BufferGeometry();geometry.setAttribute('position',new THREE.Float32BufferAttribute(stars,3));
  scene.add(new THREE.Points(geometry,new THREE.PointsMaterial({color:light?0xa2afbf:0x87a8d0,size:.025,transparent:true,opacity:.55})));
  const draw=(globalTime)=>{
    const t=globalTime-start;
    if(t<0 || t>=duration)return;
    const progress=Math.min(1,Math.max(0,t/Math.max(.5,duration-1.2)));
    const u=1-Math.pow(1-progress,3);
    renderer.setSize(width,height,false);
    if(kind==='network') {
      // Keep the graph in front of the camera; a fly-through must not end behind it.
      camera.position.set(Math.sin(u*2.3+variant)*2.2,1.6-u*.9,10-u*6);
      if(cameraMove==='crane-up')camera.position.set(1,-1+u*5,9-u*4);
      if(cameraMove==='truck-right')camera.position.set(-4+u*8,2,8-u*3);
      if(cameraMove==='orbit-left')camera.position.set(Math.sin(-.8+u*1.2)*7,2.3,Math.cos(-.8+u*1.2)*8);
      if(cameraMove==='pull-back')camera.position.set(1,1.2+u,4+u*9);
      if(cameraMove==='overhead-dive')camera.position.set(1.5,8-u*4,8-u*3);
      const target=new THREE.Vector3(0,0,-5.5);
      const distanceScale=height>width?1.8:(layout==='split-left'||layout==='split-right'?1.12:1);
      camera.position.sub(target).multiplyScalar(distanceScale).add(target);
      camera.lookAt(target);
      for(const mesh of pieces) if(mesh.userData.packet!==undefined) {
        const i=mesh.userData.packet,p=(u*(1.4+(seed%7)/10)+i/18)%1;
        const edge=edges[(i*7)%Math.max(1,edges.length)];
        if(edge)mesh.position.lerpVectors(edge[0],edge[1],p);
      }
    } else {
      // Exploded view: the camera cranes from below the stack to an overhead close-up.
      const a=-.65+u*1.4;
      camera.position.set(Math.sin(a)*8,2.4+u*3.4,Math.cos(a)*(10-u*3));
      if(cameraMove==='dolly-in')camera.position.set(4-u*2,4,12-u*5);
      if(cameraMove==='crane-up')camera.position.set(5,1+u*7,8-u*2);
      if(cameraMove==='truck-right')camera.position.set(-7+u*12,5,8);
      if(cameraMove==='pull-back')camera.position.set(2+u*2,4+u,5+u*8);
      if(cameraMove==='overhead-dive')camera.position.set(1+u*2,12-u*6,2+u*4);
      camera.lookAt(0,0,0);
      for(const mesh of pieces) {const i=mesh.userData.layer,base=mesh.userData.base;mesh.position.copy(base);mesh.position.y+=Math.sin(u*Math.PI)*(i-(pieces.length-1)/2)*.4;mesh.rotation.y=(i-3)*.025*Math.sin(u*Math.PI);}
    }
    camera.filmOffset=width>height?(layout==='split-left'?9:layout==='split-right'?-9:0):0;
    if(layout==='detail')camera.fov=38+seed%5;
    camera.updateProjectionMatrix();
    group.rotation.y=((seed%19)-9)*.012;
    renderer.render(scene,camera);
    const ctx=canvas.getContext('2d');ctx.clearRect(0,0,width,height);ctx.drawImage(renderer.domElement,0,0,width,height);
  };
  window.addEventListener('hf-seek',e=>draw(e.detail.time));
  draw(start+.001);
  return {draw};
}
window.TechMotion3D={mount};
