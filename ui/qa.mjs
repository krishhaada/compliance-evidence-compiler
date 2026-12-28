import {chromium} from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';
import fs from 'node:fs';
const browser=await chromium.launch({headless:true,executablePath:process.env.CHROMIUM_PATH||undefined,args:['--no-sandbox']});
const context=await browser.newContext({viewport:{width:1440,height:900}});const page=await context.newPage();
page.setDefaultTimeout(15000);const errors=[];page.on('pageerror',e=>errors.push(e.message));
const origin=process.env.APP_URL||'http://127.0.0.1:8001';
async function check(name){
 await page.screenshot({path:'../docs/screenshots/'+name+'.png',fullPage:true});
 const result=await new AxeBuilder({page}).withTags(['wcag2a','wcag2aa','wcag21aa']).analyze();
 console.log(name, 'axe violations:',result.violations.map(v=>v.id+': '+v.nodes.length));
 return result.violations.map(v=>({id:v.id,nodes:v.nodes.map(n=>n.target)}));
}
try{
 await page.goto(origin);
 await page.getByRole('heading',{name:'Overview'}).waitFor();
 const qa={overview:await check('overview')};
 await page.getByLabel('Dev role').selectOption('Contributor');
 await page.getByRole('link',{name:'New assessment'}).click();
 await page.locator('main select').first().selectOption('nist-csf-2-subset');
 await page.getByRole('button',{name:'Create assessment'}).click();
 await page.getByRole('button',{name:'Load synthetic demo evidence'}).click();
 
 // Poll until indexing has actually reached terminal state.
 await page.waitForFunction(()=>document.querySelectorAll('td .status.indexed').length>=26,undefined,{timeout:30000});
 await page.getByRole('button',{name:'Run assessment',exact:true}).click();
 await page.getByText('held for approval',{exact:true}).waitFor({timeout:30000});
 qa.findings=await check('findings');
 await page.getByRole('button',{name:'Report',exact:true}).click();
 await page.getByRole('button',{name:'Preview report'}).click();
 await page.getByText(/Compliance Evidence Compilation Report/).waitFor();
 if(await page.getByRole('button',{name:'Approve and publish package'}).isEnabled())throw Error('Contributor approval unexpectedly enabled');
 await page.getByLabel('Dev role').selectOption('Reviewer');
 await page.getByLabel('Reviewer comment').fill('Browser QA: reviewed synthetic evidence.');
 await page.getByRole('button',{name:'Approve and publish package'}).click();
 await page.getByRole('link',{name:'Download JSON package'}).waitFor();
 qa.approved=await check('approved');
 await page.getByRole('button',{name:'Dark mode'}).click();
 qa.dark=await check('dark');
 await page.setViewportSize({width:390,height:844});await page.getByRole('link',{name:'Overview',exact:true}).click();
 qa.mobile=await check('mobile');
 if(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth))throw Error('Mobile horizontal overflow');
 console.log('Browser errors',errors);fs.writeFileSync('../docs/browser-qa.json',JSON.stringify({qa,errors,workflow:'passed'},null,2));if(errors.length)throw Error(errors.join('; '));
}catch(e){await page.screenshot({path:'../docs/screenshots/qa-error.png',fullPage:true});throw e}finally{await browser.close()}
