import { expect, test } from '@playwright/test';
test('proves and exports a theorem using the real local API', async ({page})=>{
 await page.goto('/');
 await expect(page.getByText('Local engine connected')).toBeVisible();
 await expect(page.locator('.monaco-editor')).toBeVisible();
 await page.getByRole('button',{name:/Modus ponens/}).click();
 await page.getByRole('button',{name:/Prove theorem/}).click();
 await expect(page.getByText('PROVED',{exact:true})).toBeVisible({timeout:90000});
 await expect(page.getByText(/imp_elim/)).toBeVisible();
 const pending=page.waitForEvent('download');
 await page.getByRole('button',{name:/Export certificate/}).click();
 expect((await pending).suggestedFilename()).toBe('logos-proof.json');
 await page.getByRole('button',{name:/Addition commutativity/}).click();
 await expect(page.getByText('No derivation yet')).toBeVisible();
 await page.getByRole('button',{name:/Prove theorem/}).click();
 await expect(page.getByText('PROVED',{exact:true})).toBeVisible({timeout:90000});
});
