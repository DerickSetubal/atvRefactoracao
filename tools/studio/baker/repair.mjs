// Optional, local raster repair only. Never close gaps connected to outside ROI.
// Copy the same nearest valid pixel in both passes, retaining a valid normal.
export function repairCell(albedo,normal,size,roi,maxArea){
  if(!Number.isInteger(size)||size<1||albedo.length!==size*size*4||normal.length!==albedo.length)throw Error('Célula inválida');
  if(!Array.isArray(roi)||roi.length!==4||roi.some(x=>!Number.isInteger(x))||!Number.isInteger(maxArea)||maxArea<0)throw Error('ROI inválida');
  const [x0,y0,x1,y1]=roi;if(x0<0||y0<0||x1>size||y1>size||x0>=x1||y0>=y1)throw Error('ROI fora da célula');
  const seen=new Uint8Array(size*size),neighbors=[[-1,-1],[0,-1],[1,-1],[-1,0],[1,0],[-1,1],[0,1],[1,1]];let holes=0,pixels=0;
  for(let y=y0;y<y1;y++)for(let x=x0;x<x1;x++){
    const start=y*size+x;if(seen[start]||albedo[start*4+3]!==0)continue;
    const queue=[start],border=new Set();seen[start]=1;let open=false;
    for(let k=0;k<queue.length;k++){
      const id=queue[k],px=id%size,py=Math.floor(id/size);
      for(const [dx,dy] of neighbors){const nx=px+dx,ny=py+dy;if(nx<0||ny<0||nx>=size||ny>=size){open=true;continue;}
        const n=ny*size+nx;if(albedo[n*4+3]===0){if(nx<x0||nx>=x1||ny<y0||ny>=y1){open=true;continue;}if(!seen[n]){seen[n]=1;queue.push(n);}}
        else if(albedo[n*4+3]===255&&normal[n*4+3]===255)border.add(n);
      }
    }
    if(open||queue.length>maxArea||!border.size)continue;
    for(const id of queue){const px=id%size,py=Math.floor(id/size);let nearest=-1,best=Infinity;for(const n of border){const dx=n%size-px,dy=Math.floor(n/size)-py,d=dx*dx+dy*dy;if(d<best){best=d;nearest=n;}}for(let c=0;c<4;c++){albedo[id*4+c]=albedo[nearest*4+c];normal[id*4+c]=normal[nearest*4+c];}}
    holes++;pixels+=queue.length;
  }return{holes,pixels};
}
