import { expect, test } from '@playwright/test';

// Exercise the browser's POST Origin through Vite, not just an API health GET.
test.beforeEach(async ({ request, baseURL }) => {
  if (!baseURL) throw new Error('Missing Studio base URL');
  const response = await request.post('/api/validate', {
    headers: { Origin: new URL(baseURL).origin },
    data: { goal: 'P -> P' },
  });
  expect(response.status(), await response.text()).toBe(200);
  expect(await response.json()).toEqual({ valid: true });
});
test('proves and exports a theorem using the real local API', async ({page})=>{
 await page.goto('/');
 await expect(page.getByText('Local engine connected')).toBeVisible();
 await expect(page.locator('.monaco-editor')).toBeVisible();
 await page.getByRole('button',{name:/Modus ponens/}).click();
 await page.getByRole('button',{name:/Prove theorem/}).click();
 await expect(page.getByText('PROVED',{exact:true})).toBeVisible({timeout:90000});
 await expect(page.getByText('→E',{exact:true})).toBeVisible();
 const pending=page.waitForEvent('download');
 await page.getByRole('button',{name:/Export certificate/}).click();
 expect((await pending).suggestedFilename()).toBe('logos-proof.json');
 await page.getByRole('button',{name:/Addition commutativity/}).click();
 await expect(page.getByText('No derivation yet')).toBeVisible();
 await page.getByRole('button',{name:/Prove theorem/}).click();
 await expect(page.getByText('PROVED',{exact:true})).toBeVisible({timeout:90000});
});

test('quantifier diagnostics and Mathlib controls', async ({page})=>{
 await page.goto('/');
 await expect(page.getByText('Local engine connected')).toBeVisible();
 await page.getByRole('button',{name:/Quantified commutativity/}).click();
 const prove=page.getByRole('button',{name:/Prove theorem/});
 await expect(prove).toBeEnabled();
 await page.locator('.monaco-editor .view-lines').click();
 await page.keyboard.press('Control+a');
 await page.keyboard.insertText('forall x P(x)');
 await expect(page.locator('.diagnostic[role="alert"]')).toContainText('use forall x. P(x)');
 await expect(prove).toBeDisabled();
 await page.getByRole('button',{name:/Quantified commutativity/}).click();
 await expect(prove).toBeEnabled();
 await prove.click();
 await expect(page.getByText('PROVED',{exact:true})).toBeVisible({timeout:90000});
 await page.getByRole('button',{name:/Prime two/}).click();
 await expect(page.getByLabel('Lemma name or search query')).toBeVisible();
 await expect(page.getByLabel('Time budget (seconds)')).toHaveValue('120');
 await expect(page.getByLabel('Candidate limit')).toHaveValue('5');
});


test('proves a theorem using conventional numerical notation', async ({page}) => {
  await page.goto('/');
  await expect(page.getByText('Local engine connected')).toBeVisible();

  await page.getByRole('button', {name:/Numerical addition/}).click();

  const prove = page.getByRole('button', {name:/Prove theorem/});
  await expect(prove).toBeEnabled();

  await prove.click();

  await expect(page.getByText('PROVED', {exact:true})).toBeVisible({
    timeout:90000
  });

  await expect(
    page.getByRole('button', {name:/Export certificate/})
  ).toBeVisible();
});


test('renders arithmetic using mathematical AST notation', async ({page}) => {
  await page.goto('/');

  await expect(
    page.getByText('Local engine connected')
  ).toBeVisible();

  await page.getByRole('button', {
    name: /Numerical addition/
  }).click();

  await expect(
    page.getByTestId('math-preview')
  ).toHaveAttribute('aria-label', '2 + 2 = 4');

  await expect(
    page.getByTestId('math-preview').locator('.katex')
  ).toBeVisible();

  await page.getByRole('button', {
    name: /Prove theorem/
  }).click();

  await expect(
    page.getByText('PROVED', {exact:true})
  ).toBeVisible({timeout:90000});

  await expect(
    page.locator('.tree > summary').first()
  ).toContainText('2 + 2 = 4');

  await expect(
    page.getByRole('button', {name:/Export certificate/})
  ).toBeVisible();

  await page.getByRole('button', {
    name: /Addition commutativity/
  }).click();

  await expect(
    page.getByTestId('math-preview')
  ).toHaveAttribute(
    'aria-label',
    '∀ x, ∀ y, x + y = y + x'
  );
});


test('completes a mathematical quantifier snippet', async ({page}) => {
  await page.goto('/');

  await expect(
    page.getByText('Local engine connected')
  ).toBeVisible();

  await page.getByRole('button', {
    name:/Quantified commutativity/
  }).click();

  await page.locator('.monaco-editor .view-lines').click();

  await page.keyboard.press('Control+a');
  await page.keyboard.insertText('for');
  await page.keyboard.press('Control+Space');

  const completion=page.locator(
    '.suggest-widget.visible .monaco-list-row'
  ).filter({
    hasText:'forall'
  });

  await expect(completion).toBeVisible();

  await page.keyboard.press('Enter');
  await page.keyboard.press('Escape');

  await expect(
    page.getByTestId('math-preview')
  ).toHaveAttribute(
    'aria-label',
    '∀ x, P(x)'
  );

  await expect(
    page.getByRole('button',{name:/Prove theorem/})
  ).toBeEnabled();
});
