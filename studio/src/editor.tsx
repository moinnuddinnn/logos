import {useEffect,useState} from 'react';
import Editor, { loader } from '@monaco-editor/react';
import * as monaco from 'monaco-editor';
import EditorWorker from 'monaco-editor/esm/vs/editor/editor.worker?worker';
(self as typeof self & {MonacoEnvironment?: {getWorker: () => Worker}}).MonacoEnvironment = { getWorker: () => new EditorWorker() };
loader.config({ monaco });
monaco.languages.register({id:'logos'});
monaco.languages.setMonarchTokensProvider('logos', {tokenizer:{root:[[/\b(forall|exists|true|false)\b/,'keyword'],[/[∀∃¬∧∨→↔=!?&|<>~+*×-]+/,'operator'],[/[0-9]+/,'number'],[/[A-Za-z_][\w]*/,'identifier'],[/[(),.]/,'delimiter']]}});
monaco.editor.defineTheme('logos-dark',{base:'vs-dark',inherit:true,rules:[{token:'keyword',foreground:'B5A3FF'},{token:'operator',foreground:'78DBC9'}],colors:{'editor.background':'#131923','editor.foreground':'#E4E9F2','editorLineNumber.foreground':'#58677C','editor.lineHighlightBackground':'#1C2533'}});
export function FormulaEditor({value,onChange,readOnly=false,diagnostic=''}:{value:string;onChange:(value:string)=>void;readOnly?:boolean;diagnostic?:string}) {
 const [model,setModel]=useState<monaco.editor.ITextModel|null>(null);
 useEffect(()=>{if(!model||model.isDisposed())return;const match=diagnostic.match(/at offset (\d+)/);const pos=model.getPositionAt(match?Math.min(Number(match[1]),model.getValueLength()):0);const end=model.getPositionAt(Math.min(model.getOffsetAt(pos)+1,model.getValueLength()));monaco.editor.setModelMarkers(model,'logos-validation',diagnostic?[{severity:monaco.MarkerSeverity.Error,message:diagnostic,startLineNumber:pos.lineNumber,startColumn:pos.column,endLineNumber:end.lineNumber,endColumn:end.lineNumber===pos.lineNumber?Math.max(end.column,pos.column+1):end.column}]:[]);},[model,diagnostic,value]);
 return <Editor onMount={editor=>setModel(editor.getModel())} height="128px" language="logos" theme="logos-dark" value={value} onChange={v=>onChange(v??'')} options={{readOnly,minimap:{enabled:false},fontSize:19,lineNumbers:'on',wordWrap:'on',scrollBeyondLastLine:false,automaticLayout:true,overviewRulerLanes:0,folding:false,padding:{top:16,bottom:12},ariaLabel:'Theorem goal'}} loading={<textarea aria-label="Theorem goal" readOnly={readOnly} value={value} onChange={e=>onChange(e.target.value)}/>}/>;
}
