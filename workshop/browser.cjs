const {chromium} = require('playwright');
const {pathToFileURL} = require('node:url');
const assert = require('node:assert/strict');
const fs = require('node:fs');
(async () => {
  const browser = await chromium.launch({channel:'chrome'});
  try {
    for (const width of [375,1440]) {
      const p = await browser.newPage({viewport:{width,height:900}});
      await p.goto(pathToFileURL(__dirname + '/ZEUS.html').href);
      assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth) <= width);
      const amount = async () => (await p.innerText('#total')).replace(/\s/g,'');
      assert.ok((await amount()).startsWith('4320'));
      if (process.env.CAPTURE_DEMO) {
        const image = await p.screenshot({fullPage:true});
        fs.writeFileSync('demo-'+width+'.png',image);
        for (const piece of image.toString('base64').match(/.{1,4096}/g))
          console.log('DEMO'+width+' '+piece);
      }
      await p.uncheck('#laser');
      assert.ok((await amount()).startsWith('2880'));
      await p.uncheck('#powder');
      assert.ok(await p.isDisabled('#save'));
      await p.click('#reset');
      const dl = p.waitForEvent('download');
      await p.click('#save');
      assert.ok(fs.readFileSync(await (await dl).path(),'utf8').includes('4320.0000'));
      await p.close();
    }
  } finally { await browser.close(); }
})().catch(err=>{console.error(err);process.exitCode=1;});
