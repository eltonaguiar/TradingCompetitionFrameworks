const page = await context.newPage();
await page.goto('https://github.com/eltonaguiar/TradingCompetitionFrameworks/pull/296');
await page.waitForLoadState('domcontentloaded');
const text = await page.evaluate(() => document.body.innerText);
return text.substring(0, 8000);