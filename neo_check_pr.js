const page = await context.newPage();
await page.goto('https://github.com/eltonaguiar/TradingCompetitionFrameworks/pull/296');
await page.waitForLoadState('domcontentloaded');
return { title: await page.title(), url: page.url() };