import assert from 'node:assert/strict';
import {repairCell} from '../baker/repair.mjs';
const s=16;const a=new Uint8ClampedArray(s*s*4),n=new Uint8ClampedArray(s*s*4);
for(let y=2;y<14;y++)for(let x=2;x<14;x++){const i=(y*s+x)*4;a.set([180,100,50,255],i);n.set([128,128,255,255],i);}
for(const [x,y] of [[7,7],[7,8],[2,5],[3,5]]){a.fill(0,(y*s+x)*4,(y*s+x)*4+4);n.fill(0,(y*s+x)*4,(y*s+x)*4+4);}
const r=repairCell(a,n,s,[1,1,15,15],2);assert.deepEqual(r,{holes:1,pixels:2});assert.equal(a[(7*s+7)*4+3],255);assert.equal(n[(7*s+7)*4+2],255);assert.equal(a[(5*s+3)*4+3],0);assert.equal(a[3],0);assert.throws(()=>repairCell(a,n,s,[0,0,17,17],2));console.log('REPAIR_OK — internal hole, open gap preserved, paired normals');
