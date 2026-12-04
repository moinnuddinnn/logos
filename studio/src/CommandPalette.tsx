import {useEffect,useRef,useState} from 'react';

import {
  searchCommands,
  moveSelection,
  type Command,
  type PaletteKind
} from './commands';

type Props={
  kind:PaletteKind;
  commands:Command[];
  onDismiss:()=>void;
};

export function CommandPalette({
  kind,commands,onDismiss
}:Props){

  const dialog=useRef<HTMLDialogElement>(null);
  const input=useRef<HTMLInputElement>(null);

  const [query,setQuery]=useState('');
  const [selection,setSelection]=useState('');

  const rows=searchCommands(commands,query);

  const selected=
    rows.find(
      item=>item.id===selection&&!item.disabled
    )?.id ??
    rows.find(item=>!item.disabled)?.id ??
    '';

  const title=kind==='symbols'
    ? 'Mathematical symbol palette'
    : 'Mathematical command palette';

  useEffect(()=>{

    const element=dialog.current;

    if(!element)return;

    element.showModal();

    input.current?.focus();

    return ()=>{
      if(element.open)element.close();
    };

  },[]);

  useEffect(()=>{

    if(!selected)return;

    dialog.current?.querySelector(
      '[data-selected="true"]'
    )?.scrollIntoView({
      block:'nearest'
    });

  },[selected]);

  function dismiss(){

    dialog.current?.close();

    onDismiss();
  }

  function execute(command:Command){

    if(command.disabled)return;

    dismiss();

    command.run();
  }

  return <dialog
    ref={dialog}
    className="command-palette"
    aria-label={title}
    onCancel={event=>{
      event.preventDefault();
      dismiss();
    }}
  >

    <div className="palette-heading">

      <div>
        <strong>{title}</strong>
        <small>LOGOS STUDIO / COMMAND SYSTEM</small>
      </div>

      <button
        aria-label="Close palette"
        onClick={dismiss}
      >
        ×
      </button>

    </div>

    <input
      ref={input}
      type="search"
      aria-label="Search commands"
      placeholder={
        kind==='symbols'
          ? 'Search symbols, quantifiers, functions...'
          : 'Search mathematical commands...'
      }
      value={query}

      onChange={event=>{
        setQuery(event.target.value);
        setSelection('');
      }}

      onKeyDown={event=>{

        if(event.nativeEvent.isComposing)return;

        if(
          event.key==='ArrowDown'||
          event.key==='ArrowUp'
        ){

          event.preventDefault();

          setSelection(
            moveSelection(
              rows,
              selected,
              event.key==='ArrowDown'?1:-1
            )
          );

        }else if(event.key==='Enter'){

          event.preventDefault();

          const command=rows.find(
            item=>item.id===selected
          );

          if(command)execute(command);
        }
      }}
    />

    <div className="palette-results">

      {rows.map(command=>

        <button
          key={command.id}
          disabled={command.disabled}
          data-selected={command.id===selected}
          className={
            'palette-item'+
            (command.id===selected?' selected':'')
          }
          onClick={()=>execute(command)}
        >

          <span>{command.label}</span>

          {command.shortcut&&
            <kbd>{command.shortcut}</kbd>
          }

          {command.disabled&&
            <small>Unavailable</small>
          }

        </button>
      )}

      {!rows.length&&
        <p className="muted">
          No matching commands.
        </p>
      }

    </div>

    <div className="palette-footer">

      <span><kbd>↑</kbd> <kbd>↓</kbd> Navigate</span>

      <span><kbd>Enter</kbd> Execute</span>

      <span><kbd>Esc</kbd> Close</span>

    </div>

  </dialog>;
}
