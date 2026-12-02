import {useEffect,useImperativeHandle,useRef,useState,type Ref} from 'react';
import Editor, {loader} from '@monaco-editor/react';
import * as monaco from 'monaco-editor';
import EditorWorker from 'monaco-editor/esm/vs/editor/editor.worker?worker';

import {
  vocabulary,
  suggestions,
  offsetToUtf16,
  type MathMode
} from './mathLanguage';

(self as typeof self & {
  MonacoEnvironment?: {getWorker:()=>Worker}
}).MonacoEnvironment = {
  getWorker:()=>new EditorWorker()
};

loader.config({monaco});

const modes:MathMode[]=[
  'prop',
  'fol',
  'pa',
  'recursive',
  'mathlib'
];

for(const mode of modes) {
  const language='logos-'+mode;

  monaco.languages.register({id:language});

  monaco.languages.setMonarchTokensProvider(language,{
    tokenizer:{
      root:[
        [
          mode==='prop'
            ? /\b(true|false)\b/
            : /\b(forall|exists|true|false)\b/,
          'keyword'
        ],
        [/[∀∃¬∧∨→↔=!?&|<>~+*×-]+/,'operator'],
        [/[0-9]+/,'number'],
        [/[\p{L}_][\p{L}\p{N}_]*/u,'identifier'],
        [/[(),.]/,'delimiter']
      ]
    }
  });

  monaco.languages.setLanguageConfiguration(language,{
    wordPattern:/[\p{L}_][\p{L}\p{N}_]*/gu,

    brackets:[
      ['(',')']
    ],

    autoClosingPairs:[
      {open:'(',close:')'}
    ],

    surroundingPairs:[
      {open:'(',close:')'}
    ]
  });

  monaco.languages.registerCompletionItemProvider(language,{
    provideCompletionItems(model,position) {
      const word=model.getWordUntilPosition(position);
      const fullWord=model.getWordAtPosition(position);

      const start=new monaco.Position(
        position.lineNumber,
        word.startColumn
      );

      const prefix=model.getValueInRange(
        new monaco.Range(
          1,1,start.lineNumber,start.column
        )
      );

      const range=new monaco.Range(
        position.lineNumber,
        word.startColumn,
        position.lineNumber,
        fullWord?.endColumn ?? position.column
      );

      return {
        suggestions:suggestions(mode,prefix).map((item,i)=>({
          label:item.label,

          kind:item.snippet
            ? monaco.languages.CompletionItemKind.Snippet
            : monaco.languages.CompletionItemKind.Keyword,

          insertText:item.insertText,

          insertTextRules:item.snippet
            ? monaco.languages.CompletionItemInsertTextRule.InsertAsSnippet
            : undefined,

          detail:item.detail,
          filterText:item.label,
          sortText:String(i).padStart(4,'0'),
          range
        }))
      };
    }
  });

  monaco.languages.registerHoverProvider(language,{
    provideHover(model,position) {
      const word=model.getWordAtPosition(position);

      const token=word?.word ??
        model.getLineContent(position.lineNumber)
          .charAt(position.column-1);

      const item=vocabulary(mode).find(
        entry=>entry.label===token ||
          entry.insertText===token ||
          (token==='∀' && entry.label==='forall') ||
          (token==='∃' && entry.label==='exists')
      );

      if(!item) return null;

      return {
        contents:[
          {value:'**'+item.label+'**'},
          {value:item.detail},
          {value:'*Editor vocabulary; not a proof or type check.*'}
        ]
      };
    }
  });
}

monaco.editor.defineTheme('logos-dark',{
  base:'vs-dark',
  inherit:true,

  rules:[
    {token:'keyword',foreground:'B5A3FF'},
    {token:'operator',foreground:'78DBC9'},
    {token:'number',foreground:'E8BC79'}
  ],

  colors:{
    'editor.background':'#131923',
    'editor.foreground':'#E4E9F2',
    'editorLineNumber.foreground':'#58677C',
    'editor.lineHighlightBackground':'#1C2533'
  }
});

export type FormulaEditorCommands={
  insert:(text:string)=>boolean;
};

type EditorProps={
  commandRef?:Ref<FormulaEditorCommands>;
  value:string;
  mode:MathMode;
  onChange:(value:string)=>void;
  readOnly?:boolean;
  diagnostic?:string;
};

export function FormulaEditor({
  value,
  mode,
  onChange,
  readOnly=false,
  diagnostic='',
  commandRef
}:EditorProps) {

  const editorRef=useRef<monaco.editor.IStandaloneCodeEditor|null>(null);

  useImperativeHandle(commandRef,()=>({

    insert(text:string){

      const editor=editorRef.current;
      const model=editor?.getModel();
      const selection=editor?.getSelection();

      if(
        readOnly||
        !editor||
        !model||
        model.isDisposed()||
        !selection
      )return false;

      const start=model.getOffsetAt(
        selection.getStartPosition()
      );

      editor.pushUndoStop();

      const changed=editor.executeEdits(
        'logos-symbol-palette',
        [{
          range:selection,
          text,
          forceMoveMarkers:true
        }]
      );

      if(!changed)return false;

      editor.setPosition(
        model.getPositionAt(start+text.length)
      );

      editor.pushUndoStop();
      editor.focus();

      return true;
    }

  }),[readOnly]);

  const [model,setModel]=
    useState<monaco.editor.ITextModel|null>(null);

  useEffect(()=>{
    if(!model||model.isDisposed())return;

    if(!diagnostic) {
      monaco.editor.setModelMarkers(
        model,'logos-validation',[]
      );
      return;
    }

    const match=diagnostic.match(/at offset (\d+)/);
    const source=model.getValue();

    const index=match
      ? offsetToUtf16(source,Number(match[1]))
      : 0;

    const next=match
      ? offsetToUtf16(source,Number(match[1])+1)
      : Math.min(1,source.length);

    const pos=model.getPositionAt(index);
    const end=model.getPositionAt(next);

    monaco.editor.setModelMarkers(
      model,
      'logos-validation',
      [{
        severity:monaco.MarkerSeverity.Error,
        message:diagnostic,
        startLineNumber:pos.lineNumber,
        startColumn:pos.column,
        endLineNumber:end.lineNumber,
        endColumn:end.column
      }]
    );

  },[model,diagnostic,value]);

  return <Editor
    onMount={editor=>{
      editorRef.current=editor;
      setModel(editor.getModel());
    }}
    height="128px"
    language={'logos-'+mode}
    theme="logos-dark"
    value={value}
    onChange={v=>onChange(v??'')}

    options={{
      readOnly,
      minimap:{enabled:false},
      fontSize:19,
      lineNumbers:'on',
      wordWrap:'on',
      scrollBeyondLastLine:false,
      automaticLayout:true,
      overviewRulerLanes:0,
      folding:false,
      padding:{top:16,bottom:12},
      ariaLabel:'Theorem goal',

      quickSuggestions:true,
      quickSuggestionsDelay:150,
      suggestOnTriggerCharacters:true,
      suggestSelection:'first',
      snippetSuggestions:'top',
      wordBasedSuggestions:'off',
      autoClosingBrackets:'always',
      autoSurround:'languageDefined',
      bracketPairColorization:{enabled:true},

      hover:{
        enabled:true,
        delay:300
      }
    }}

    loading={
      <textarea
        aria-label="Theorem goal"
        readOnly={readOnly}
        value={value}
        onChange={e=>onChange(e.target.value)}
      />
    }
  />;
}
