const assert = require('node:assert/strict');
const estimate = require('./cost.js');
const v = {qty:10,stock:100,laser:true,powder:true,length:2,meter:40,holes:3,pierce:5,
  setup:250,width:500,height:400,faces:2,area:0,rate:300,layers:1,prep:200,markup:20,minimum:0};
assert.deepEqual(estimate(v),{length:20,surface:4,cut:1200,coat:1400,material:1000,base:3600,total:4320,unit:432});
assert.equal(estimate({...v,powder:false}).total,2640);
assert.equal(estimate({...v,laser:false}).total,2880);
assert.equal(estimate({...v,minimum:5000}).unit,500);
assert.equal(estimate({...v,area:1,layers:2}).coat,6200);
assert.throws(()=>estimate({...v,qty:0}),RangeError);

// Scenarios in docs/order.ru.md
assert.equal(estimate({...v,stock:0}).total,3120);
assert.equal(estimate({...v,laser:false,stock:0}).total,1680);
assert.equal(estimate({...v,layers:2}).total,5760);
assert.equal(estimate({...v,area:0.35}).surface,3.5);
