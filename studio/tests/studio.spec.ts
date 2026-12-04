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

  await page.getByRole('button',{
    name:'Compact view',exact:true
  }).click();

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


test('visualizes verified Fitch subproofs and inference dependencies', async ({page}) => {
  await page.goto('/');

  await expect(
    page.getByText('Local engine connected')
  ).toBeVisible();

  await page.getByRole('button',{
    name:/Conjunction commutativity/
  }).click();

  const prove=page.getByRole('button',{
    name:/Prove theorem/
  });

  await expect(prove).toBeEnabled();
  await prove.click();

  await expect(
    page.getByText('PROVED',{exact:true})
  ).toBeVisible({timeout:90000});

  const proof=page.getByRole('table',{
    name:'Fitch natural deduction'
  });

  await expect(proof).toBeVisible();

  await expect(
    proof.locator('.fitch-rail.opens').first()
  ).toBeVisible();

  await expect(
    proof.locator('.fitch-rail.closes').first()
  ).toBeVisible();

  const introduction=proof.locator(
    '.fitch-row[data-rule="imp_intro"]'
  ).last();

  await expect(introduction).toBeVisible();

  const block=introduction.getByRole('button',{
    name:/Subproof/
  }).first();

  await block.click();

  await expect(
    proof.locator('.fitch-row.highlighted').first()
  ).toBeVisible();

  await page.getByRole('button',{
    name:'Clear selection'
  }).click();

  await expect(
    proof.locator('.fitch-row.highlighted')
  ).toHaveCount(0);

  await introduction.getByRole('button',{
    name:'→I',
    exact:true
  }).click();

  await expect(
    page.getByText(
      'Discharge an assumption to introduce an implication.'
    )
  ).toBeVisible();

  const pending=page.waitForEvent('download');

  await page.getByRole('button',{
    name:'Export Fitch proof'
  }).click();

  expect(
    (await pending).suggestedFilename()
  ).toBe('logos-fitch-proof.txt');

  await expect(
    page.getByRole('button',{
      name:/Export certificate/
    })
  ).toBeVisible();
});


test('explores verified Gentzen inference trees', async ({page})=>{
  await page.goto('/');

  await expect(
    page.getByText('Local engine connected')
  ).toBeVisible();

  await page.getByRole('button',{
    name:/Numerical addition/
  }).click();

  const prove=page.getByRole('button',{
    name:/Prove theorem/
  });

  await expect(prove).toBeEnabled();
  await prove.click();

  await expect(
    page.getByText('PROVED',{exact:true})
  ).toBeVisible({timeout:90000});

  const tree=page.getByTestId('gentzen-tree');

  await expect(tree).toBeVisible();

  await expect(
    tree.locator(
      '[data-node="1"] > .gentzen-conclusion .gentzen-formula'
    )
  ).toHaveText('2 + 2 = 4');

  await expect(
    tree.locator('.inference-bar').first()
  ).toBeVisible();

  await page.getByRole('button',{
    name:'Select proof node 1.1',
    exact:true
  }).click();

  await expect(
    page.getByTestId('gentzen-selected')
  ).toContainText('Node 1.1 ·');

  await page.getByRole('button',{
    name:'Focus selected subtree'
  }).click();

  await expect(
    tree.locator('[data-node="1.1"]')
  ).toBeVisible();

  await expect(
    tree.locator('[data-node="1"]')
  ).toHaveCount(0);

  await page.getByRole('button',{
    name:'Parent',exact:true
  }).click();

  await expect(
    tree.locator('[data-node="1"]')
  ).toBeVisible();

  await page.getByLabel('Display depth').selectOption('3');

  const pending=page.waitForEvent('download');

  await page.getByRole('button',{
    name:'Export proof tree'
  }).click();

  expect(
    (await pending).suggestedFilename()
  ).toBe('logos-proof-tree.txt');

  await expect(
    page.getByRole('button',{
      name:/Export certificate/
    })
  ).toBeVisible();
});


test('explores a verified propositional dependency graph', async ({page})=>{
  await page.goto('/');

  await expect(
    page.getByText('Local engine connected')
  ).toBeVisible();

  await page.getByRole('button',{
    name:/Modus ponens/
  }).click();

  const prove=page.getByRole('button',{
    name:/Prove theorem/
  });

  await expect(prove).toBeEnabled();
  await prove.click();

  await expect(
    page.getByText('PROVED',{exact:true})
  ).toBeVisible({timeout:90000});

  await page.getByRole('button',{
    name:'Graph view',exact:true
  }).click();

  const canvas=page.getByTestId(
    'proof-graph-canvas'
  );

  await expect(canvas).toBeVisible();

  await expect(
    canvas.locator('.react-flow__node').first()
  ).toBeVisible();

  await expect(
    canvas.locator('.react-flow__edge').first()
  ).toBeVisible();

  await expect(
    page.getByTestId('graph-formula')
  ).toHaveText('Q');

  await page.getByLabel(
    'Inspect graph node'
  ).selectOption('L1');

  await expect(
    page.getByTestId('graph-selected')
  ).toContainText('Node L1');

  await page.getByRole('checkbox',{
    name:'Highlight dependencies'
  }).check();

  await expect(
    page.getByText(
      '1 highlighted node(s), including the selected occurrence.'
    )
  ).toBeVisible();

  const pending=page.waitForEvent('download');

  await page.getByRole('button',{
    name:'Export graph JSON'
  }).click();

  expect(
    (await pending).suggestedFilename()
  ).toBe('logos-proof-graph.json');

  await page.getByRole('button',{
    name:'Derivation view',exact:true
  }).click();

  await expect(
    page.getByRole('table',{
      name:'Fitch natural deduction'
    })
  ).toBeVisible();
});


test('visualizes verified arithmetic proof dependencies', async ({page})=>{
  await page.goto('/');

  await expect(
    page.getByText('Local engine connected')
  ).toBeVisible();

  await page.getByRole('button',{
    name:/Numerical addition/
  }).click();

  const prove=page.getByRole('button',{
    name:/Prove theorem/
  });

  await expect(prove).toBeEnabled();
  await prove.click();

  await expect(
    page.getByText('PROVED',{exact:true})
  ).toBeVisible({timeout:90000});

  await page.getByRole('button',{
    name:'Graph view',exact:true
  }).click();

  await expect(
    page.getByTestId('proof-graph-canvas')
  ).toBeVisible();

  await expect(
    page.getByTestId('graph-formula')
  ).toHaveText('2 + 2 = 4');

  await page.getByLabel(
    'Inspect graph node'
  ).selectOption('T1.1');

  await expect(
    page.getByTestId('graph-selected')
  ).toContainText('Node T1.1');

  await page.getByRole('button',{
    name:'Select goal',exact:true
  }).click();

  await expect(
    page.getByTestId('graph-selected')
  ).toContainText('Node T1 ·');

  await expect(
    page.getByRole('button',{
      name:/Export certificate/
    })
  ).toBeVisible();

  await page.getByRole('button',{
    name:'Derivation view',exact:true
  }).click();

  await expect(
    page.getByTestId('gentzen-tree')
  ).toBeVisible();
});


test('persists mathematical projects across browser reloads', async ({page}) => {

  await page.goto('/');

  await expect(
    page.getByText('Local engine connected')
  ).toBeVisible();

  await page.getByRole('button',{
    name:/Modus ponens/
  }).click();

  const prove=page.getByRole('button',{
    name:/Prove theorem/
  });

  await expect(prove).toBeEnabled();

  const workspace=page.locator('.workspace-card');

  await workspace.locator('summary').click();

  const status=workspace.getByRole('status');

  const name='Logic research '+Date.now();

  await workspace.getByLabel(
    'New project name'
  ).fill(name);

  await workspace.getByRole('button',{
    name:'Create project',
    exact:true
  }).click();

  await expect(status).toHaveText(
    'Project created.'
  );

  await workspace.getByLabel(
    'Snapshot title'
  ).fill('Modus ponens research');

  await workspace.getByLabel(
    'Research notes'
  ).fill('Investigate implication elimination.');

  await workspace.getByRole('button',{
    name:'Save theorem snapshot',
    exact:true
  }).click();

  await expect(status).toHaveText(
    'Mathematical snapshot saved.'
  );

  await page.reload();

  await expect(
    page.getByText('Local engine connected')
  ).toBeVisible();

  await workspace.locator('summary').click();

  await workspace.getByLabel(
    'Research project'
  ).selectOption({label:name});

  await workspace.getByLabel(
    'Search saved theorems'
  ).fill('modus');

  const load=workspace.getByRole('button',{
    name:'Load Modus ponens research',
    exact:true
  });

  await load.click();

  await expect(status).toHaveText(
    'Mathematical snapshot restored.'
  );

  await expect(
    workspace.getByLabel('Research notes')
  ).toHaveValue(
    'Investigate implication elimination.'
  );

  await expect(
    page.getByTestId('math-preview')
  ).toHaveAttribute('aria-label','Q');

  await expect(prove).toBeEnabled();

  await prove.click();

  await expect(
    page.getByText('PROVED',{exact:true})
  ).toBeVisible({timeout:90000});

  await expect(load).toBeEnabled();

  await load.click();

  await expect(
    page.getByText('No derivation yet')
  ).toBeVisible();

  await expect(
    page.getByRole('button',{
      name:/Export certificate/
    })
  ).toHaveCount(0);

});


test('archives and independently restores a historical proof', async ({page})=>{

  await page.goto('/');

  await expect(
    page.getByText('Local engine connected')
  ).toBeVisible();

  await page.getByRole('button',{
    name:/Modus ponens/
  }).click();

  const workspace=page.locator('.workspace-card');

  await workspace.locator('summary').first().click();

  const name='Proof history '+Date.now();

  await workspace.getByLabel(
    'New project name'
  ).fill(name);

  await workspace.getByRole('button',{
    name:'Create project',
    exact:true
  }).click();

  await workspace.getByLabel(
    'Snapshot title'
  ).fill('Historical modus ponens');

  await workspace.getByRole('button',{
    name:'Save theorem snapshot',
    exact:true
  }).click();

  const prove=page.getByRole('button',{
    name:/Prove theorem/
  });

  await expect(prove).toBeEnabled();

  await prove.click();

  await expect(
    page.getByText('PROVED',{exact:true})
  ).toBeVisible({timeout:90000});

  await workspace.getByRole('button',{
    name:'History Historical modus ponens',
    exact:true
  }).click();

  const history=page.locator('.history-panel');

  await history.getByRole('button',{
    name:'Archive current attempt',
    exact:true
  }).click();

  await expect(
    history.getByRole('status')
  ).toHaveText('Proof attempt archived.');

  await page.reload();

  await expect(
    page.getByText('Local engine connected')
  ).toBeVisible();

  await workspace.locator('summary').first().click();

  await workspace.getByLabel(
    'Research project'
  ).selectOption({label:name});

  await workspace.getByRole('button',{
    name:'History Historical modus ponens',
    exact:true
  }).click();

  await history.getByRole('button',{
    name:'Inspect attempt',
    exact:true
  }).click();

  await expect(
    history.getByText('Verified at archival: YES')
  ).toBeVisible();

  await history.getByRole('button',{
    name:'Reverify and restore proof',
    exact:true
  }).click();

  await expect(
    history.getByRole('status')
  ).toHaveText(
    'Historical certificate independently reverified.',
    {timeout:90000}
  );

  await expect(
    page.getByRole('table',{
      name:'Fitch natural deduction'
    })
  ).toBeVisible();

  await expect(
    page.getByRole('button',{
      name:/Export certificate/
    })
  ).toBeVisible();
});


test('isolates mathematical proof results between documents', async ({page})=>{

  await page.goto('/');

  await expect(
    page.getByText('Local engine connected')
  ).toBeVisible();

  const active=page.locator(
    '.document-pane:not([hidden])'
  );

  await active.getByRole('button',{
    name:/Modus ponens/
  }).click();

  const prove=active.getByRole('button',{
    name:/Prove theorem/
  });

  await expect(prove).toBeEnabled();

  await prove.click();

  await expect(
    active.getByText('PROVED',{exact:true})
  ).toBeVisible({timeout:90000});

  await page.getByRole('button',{
    name:'+ New document',
    exact:true
  }).click();

  await expect(active).toHaveAttribute(
    'data-document','2'
  );

  await expect(
    active.getByText('No derivation yet')
  ).toBeVisible();

  await active.getByRole('button',{
    name:/Numerical addition/
  }).click();

  await expect(prove).toBeEnabled();

  await prove.click();

  await expect(
    active.getByText('PROVED',{exact:true})
  ).toBeVisible({timeout:90000});

  await expect(
    active.getByTestId('gentzen-tree')
  ).toBeVisible();

  await page.getByRole('button',{
    name:'Document 1',
    exact:true
  }).click();

  await expect(
    active.getByTestId('math-preview')
  ).toHaveAttribute('aria-label','Q');

  await expect(
    active.getByRole('table',{
      name:'Fitch natural deduction'
    })
  ).toBeVisible();

  await page.getByRole('button',{
    name:'Document 2',
    exact:true
  }).click();

  await expect(
    active.getByTestId('math-preview')
  ).toHaveAttribute('aria-label','2 + 2 = 4');

  await expect(
    active.getByTestId('gentzen-tree')
  ).toBeVisible();

  page.once('dialog',dialog=>dialog.accept());

  await page.getByRole('button',{
    name:'Close Document 2',
    exact:true
  }).click();

  await expect(active).toHaveAttribute(
    'data-document','1'
  );

  await expect(
    active.getByRole('table',{
      name:'Fitch natural deduction'
    })
  ).toBeVisible();

});


test('persists mathematical IDE layout preferences', async ({page})=>{

  await page.setViewportSize({
    width:1440,
    height:900
  });

  await page.goto('/');

  const explorer=page.getByRole('separator',{
    name:'Resize explorer',
    exact:true
  });

  await expect(explorer).toBeVisible();

  await expect(explorer).toHaveAttribute(
    'aria-valuenow','236'
  );

  await explorer.press('ArrowRight');

  await expect(explorer).toHaveAttribute(
    'aria-valuenow','252'
  );

  await page.getByRole('button',{
    name:'Hide inspector',
    exact:true
  }).click();

  await expect(
    page.locator('.inspector')
  ).toBeHidden();

  await page.reload();

  await expect(explorer).toHaveAttribute(
    'aria-valuenow','252'
  );

  await expect(
    page.getByRole('button',{
      name:'Show inspector',
      exact:true
    })
  ).toBeVisible();

  await page.getByRole('button',{
    name:'Reset layout',
    exact:true
  }).click();

  await expect(explorer).toHaveAttribute(
    'aria-valuenow','236'
  );

  await expect(
    page.locator('.inspector')
  ).toBeVisible();

});


test('imports exports and opens mathematical projects in new documents',
  async ({page,request})=>{

    const project=await request.post('/api/workspace/projects',{
      data:{name:'Portable research '+Date.now()}
    });

    expect(project.status()).toBe(201);

    const savedProject=await project.json();

    const snapshot=await request.post(
      `/api/workspace/projects/${savedProject.id}/snapshots`,
      {
        data:{
          title:'Quantified identity',
          notes:'Investigate reflexivity of equality.',
          problem:{
            mode:'fol',
            goal:'forall x. x=x'
          }
        }
      }
    );

    expect(snapshot.status()).toBe(201);

    await page.goto('/');

    await expect(
      page.getByText('Local engine connected')
    ).toBeVisible();

    const library=page.locator('.project-library');

    await library.locator('summary').click();

    await library.getByLabel('Library project').selectOption(
      savedProject.id
    );

    const pending=page.waitForEvent(
      'download',{timeout:15000}
    ).then(
      download=>({download,error:null}),
      error=>({download:null,error:String(error)})
    );

    const [response]=await Promise.all([
      page.waitForResponse(
        response=>new URL(response.url()).pathname===
          `/api/workspace/projects/${savedProject.id}/export`,
        {timeout:15000}
      ),

      library.getByRole('button',{
        name:'Export selected project',
        exact:true
      }).click()
    ]);

    expect(
      response.status(),
      await response.text()
    ).toBe(200);

    const result=await pending;

    expect(result.error).toBeNull();

    const archive=result.download!;

    const path=test.info().outputPath('logos-project.json');

    await archive.saveAs(path);

    await library.getByLabel(
      'Import project archive'
    ).setInputFiles(path);

    await expect(
      library.getByRole('status')
    ).toHaveText('Mathematical project imported.');

    await library.getByRole('button',{
      name:'Open Quantified identity in new document',
      exact:true
    }).click();

    const active=page.locator(
      '.document-pane:not([hidden])'
    );

    await expect(active).toHaveAttribute(
      'data-document','2'
    );

    const tab=page.getByTestId('document-tab-2');

    await expect(tab).toHaveAttribute(
      'aria-label','Quantified identity'
    );

    await expect(tab).toHaveAttribute(
      'data-unsaved','false'
    );

    await expect(
      active.getByLabel('Research notes')
    ).toHaveValue(
      'Investigate reflexivity of equality.'
    );

    await expect(
      active.getByRole('button',{
        name:/Prove theorem/
      })
    ).toBeEnabled();

    await expect(
      active.getByText('No derivation yet')
    ).toBeVisible();

    page.once('dialog',dialog=>
      dialog.accept('Equality experiment')
    );

    await page.getByRole('button',{
      name:'Rename active document',
      exact:true
    }).click();

    await expect(tab).toHaveAttribute(
      'aria-label','Equality experiment'
    );

    await active.getByRole('button',{
      name:/Numerical addition/
    }).click();

    await expect(tab).toHaveAttribute(
      'data-unsaved','true'
    );

    await page.getByRole('button',{
      name:'Document 1',
      exact:true
    }).click();

    await expect(active).toHaveAttribute(
      'data-document','1'
    );

    await expect(
      active.getByTestId('math-preview')
    ).toHaveAttribute(
      'aria-label','P ∧ Q → Q ∧ P'
    );
});


test('routes mathematical palette commands to the active document',
  async ({page})=>{

    await page.goto('/');

    await expect(
      page.getByText('Local engine connected')
    ).toBeVisible();

    await page.keyboard.press('Control+Shift+P');

    const commands=page.getByRole('dialog',{
      name:'Mathematical command palette'
    });

    await expect(commands).toBeVisible();

    const search=commands.getByRole('searchbox',{
      name:'Search commands'
    });

    await search.fill('new document');
    await search.press('Enter');

    const active=page.locator(
      '.document-pane:not([hidden])'
    );

    await expect(active).toHaveAttribute(
      'data-document','2'
    );

    await expect(commands).toHaveCount(0);

    await active.locator(
      '.monaco-editor .view-lines'
    ).click();

    await page.keyboard.press('Control+a');

    await page.keyboard.insertText('P P');

    await page.keyboard.press('Home');
    await page.keyboard.press('ArrowRight');

    await page.keyboard.press('Control+Shift+M');

    const symbols=page.getByRole('dialog',{
      name:'Mathematical symbol palette'
    });

    await expect(symbols).toBeVisible();

    const symbolSearch=symbols.getByRole('searchbox',{
      name:'Search commands'
    });

    await symbolSearch.fill('quantifier');

    await expect(
      symbols.getByText('No matching commands.')
    ).toBeVisible();

    await symbolSearch.fill('implication');
    await symbolSearch.press('Enter');

    await expect(symbols).toHaveCount(0);

    await expect(
      active.getByTestId('math-preview')
    ).toHaveAttribute('aria-label','P → P');

    await expect(
      active.getByRole('button',{
        name:/Prove theorem/
      })
    ).toBeEnabled();

    await page.keyboard.press('Control+Enter');

    await expect(
      active.getByText('PROVED',{exact:true})
    ).toBeVisible({timeout:90000});

    await page.keyboard.press('Alt+1');

    await expect(active).toHaveAttribute(
      'data-document','1'
    );

    await expect(
      active.getByTestId('math-preview')
    ).toHaveAttribute(
      'aria-label','P ∧ Q → Q ∧ P'
    );

    await expect(
      active.getByText('No derivation yet')
    ).toBeVisible();

    await page.keyboard.press('Control+Shift+P');

    await expect(commands).toBeVisible();

    await page.keyboard.press('Escape');

    await expect(commands).toHaveCount(0);
});


test('saves mathematical snapshots through the keyboard command',
  async ({page,request})=>{

    const response=await request.post(
      '/api/workspace/projects',
      {
        data:{name:'Keyboard research '+Date.now()}
      }
    );

    expect(response.status()).toBe(201);

    const project=await response.json();

    await page.goto('/');

    await expect(
      page.getByText('Local engine connected')
    ).toBeVisible();

    const active=page.locator(
      '.document-pane:not([hidden])'
    );

    await active.getByRole('button',{
      name:/Modus ponens/
    }).click();

    await expect(
      active.getByRole('button',{
        name:/Prove theorem/
      })
    ).toBeEnabled();

    await page.keyboard.press('Control+s');

    const workspace=active.locator('.workspace-card');

    await expect(
      workspace.getByLabel('Research project')
    ).toBeVisible();

    await workspace.getByLabel(
      'Research project'
    ).selectOption(project.id);

    await workspace.getByLabel(
      'Snapshot title'
    ).fill('Keyboard modus ponens');

    await workspace.getByLabel(
      'Research notes'
    ).fill('Saved through the mathematical command system.');

    await page.keyboard.press('Control+s');

    await expect(
      workspace.getByRole('status')
    ).toHaveText('Mathematical snapshot saved.');

    const saved=await request.get(
      `/api/workspace/projects/${project.id}/snapshots`
    );

    expect(saved.status()).toBe(200);

    const data=await saved.json();

    expect(data.items).toHaveLength(1);

    expect(data.items[0].title).toBe(
      'Keyboard modus ponens'
    );

    await expect(
      page.getByTestId('document-tab-1')
    ).toHaveAttribute('data-unsaved','false');
});


test('runs graphical mathematical kernel diagnostics',
  async ({page})=>{

    await page.goto('/');

    await expect(
      page.getByText('Local engine connected')
    ).toBeVisible();

    await page.getByRole('button',{
      name:'LOGOS Doctor',
      exact:true
    }).click();

    const panel=page.getByTestId('doctor-panel');

    await expect(panel).toHaveAttribute('open','');

    await panel.getByRole('button',{
      name:'Run diagnostics',
      exact:true
    }).click();

    await expect(
      panel.getByRole('status')
    ).toHaveText(
      'All executed diagnostics passed.',
      {timeout:90000}
    );

    const table=panel.getByRole('table',{
      name:'System diagnostic results'
    });

    await expect(table.locator('tbody tr')).toHaveCount(5);

    for(const name of [
      'Python runtime',
      'prop kernel',
      'fol kernel',
      'pa kernel',
      'recursive kernel'
    ]){

      const row=table.getByRole('row').filter({
        hasText:name
      });

      await expect(
        row.getByText('PASS',{exact:true})
      ).toBeVisible();
    }

    const [file]=await Promise.all([

      page.waitForEvent('download',{timeout:15000}),

      panel.getByRole('button',{
        name:'Export diagnostic report'
      }).click()

    ]);

    expect(file.suggestedFilename()).toBe(
      'logos-doctor-report.json'
    );

    const {readFile}=await import('node:fs/promises');

    const report=JSON.parse(
      await readFile(await file.path(),'utf8')
    );

    expect(report.ok).toBe(true);
    expect(report.profile).toBe('core');
    expect(report.checks).toHaveLength(5);

    await page.getByRole('button',{
      name:'+ New document',
      exact:true
    }).click();

    await expect(table).toBeVisible();

    await page.getByRole('button',{
      name:'LOGOS Doctor',
      exact:true
    }).click();

    await expect(table).toBeHidden();

    await page.keyboard.press('Control+Shift+P');

    const palette=page.getByRole('dialog',{
      name:'Mathematical command palette'
    });

    await palette.getByRole('searchbox').fill('doctor');

    await palette.getByRole('searchbox').press('Enter');

    await expect(table).toBeVisible();
});


test('displays diagnostic failures without declaring success',
  async ({page})=>{

    await page.route('**/api/diagnostics',async route=>{

      await route.fulfill({
        json:{
          schema:1,
          version:'0.3.0',
          profile:'environment',
          ok:false,
          checks:[
            {
              name:'Test kernel',
              status:'FAIL',
              detail:'Simulated diagnostic failure',
              duration_ms:20
            },
            {
              name:'Optional checkpoint',
              status:'SKIP',
              detail:'Resource unavailable',
              duration_ms:0
            }
          ]
        }
      });
    });

    await page.goto('/');

    await expect(
      page.getByText('Local engine connected')
    ).toBeVisible();

    await page.getByRole('button',{
      name:'LOGOS Doctor',
      exact:true
    }).click();

    const panel=page.getByTestId('doctor-panel');

    await panel.getByLabel(
      'Diagnostic profile'
    ).selectOption('environment');

    await panel.getByRole('button',{
      name:'Run diagnostics',
      exact:true
    }).click();

    await expect(
      panel.getByRole('status')
    ).toHaveText('Environment issues detected.');

    await expect(
      panel.getByText('FAIL',{exact:true})
    ).toBeVisible();

    await expect(
      panel.getByText('SKIP',{exact:true})
    ).toBeVisible();

    await expect(
      panel.getByText('All executed diagnostics passed.')
    ).toHaveCount(0);
});
