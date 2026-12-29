import assert from 'node:assert/strict';
import test from 'node:test';
import {validate} from '../src/editorial-plan.ts';

const shot = {start:1,end:2,video:'shot.mp4',approved:true,license:'Owned',source:'Camera'};
const plan = {durationSeconds:3,titleEnd:1,words:[],breaks:[],inserts:[shot]};
test('silent caption track and adjacent inserts',()=>{
  validate({...plan,inserts:[shot,{...shot,start:2,end:3}]});
});
test('reject unreviewed or overlapping footage',()=>{
  for(const change of [{approved:false},{license:''},{source:''},{video:''},{end:4}]){
    assert.throws(()=>validate({...plan,inserts:[{...shot,...change}]}),/insert/);
  }
  assert.throws(()=>validate({...plan,inserts:[shot,shot]}),/insert/);
});
test('reject missing words and reversed timing',()=>{
  assert.throws(()=>validate({...plan,breaks:[1]}),/breaks/);
  assert.throws(()=>validate({...plan,words:[{text:'Hi',start:1,end:0}]}),/timing/);
});
