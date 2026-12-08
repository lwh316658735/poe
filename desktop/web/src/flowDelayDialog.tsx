import {useState} from 'react'
import {isEdgeDelay, maxEdgeDelayMs, withEdgeDelay} from './flowDelay'
import {edgeKey, portLabel} from './flowGraph'
import {Field, Modal} from './forms'
import {type FlowEdge, type FlowGraph} from './model'

type DelayChange = {kind:'remove'} | {kind:'set' | 'add' | 'modify'; duration:number}

export function FlowDelayDialog({graph, labels, edgeId, update, close}: {
  graph: FlowGraph; labels: ReadonlyMap<string, string>; edgeId?: string;
  update: (edges: FlowEdge[]) => void; close: () => void;
}) {
  const edge = edgeId === undefined ? undefined : graph.edges.find(value => edgeKey(value) === edgeId)
  const [input, setInput] = useState(String(edge?.delay_ms ?? 100))
  if (edgeId !== undefined && !edge) {
    return <Modal title="连线延迟" close={close}><p>这条连线已删除。</p></Modal>
  }
  const duration = Number(input)
  const valid = isEdgeDelay(duration)
  const configured = graph.edges.filter(value => value.delay_ms !== undefined).length
  const source = edge && graph.nodes.find(node => node.id === edge.from)
  const label = (id: string) => labels.get(id) ?? id

  function apply(change: DelayChange) {
    const updated = graph.edges.map(value => {
      if (edgeId !== undefined && edgeKey(value) !== edgeId) return value
      const hasDelay = value.delay_ms !== undefined
      if (change.kind === 'add' && hasDelay) return value
      if ((change.kind === 'modify' || change.kind === 'remove') && !hasDelay) return value
      return withEdgeDelay(value, change.kind === 'remove' ? undefined : change.duration)
    })
    update(updated)
    close()
  }

  return <Modal title={edge ? '连线延迟' : '批量设置连线延迟'} close={close}>
    <div className="stack">
      {edge ? <p className="muted">{label(edge.from)} · {portLabel(source, edge.port)} → {label(edge.to)}</p>
        : <p className="muted">{graph.edges.length} 条连线中有 {configured} 条已设置延迟。</p>}
      <Field label="延迟（毫秒，大于 0）"><input type="number" min={0} max={maxEdgeDelayMs} step="any" value={input}
        onChange={event => setInput(event.target.value)} onKeyDown={event => {
          if (event.key !== 'Enter') return
          event.preventDefault()
          if (edge && valid) apply({kind:'set', duration})
        }}/></Field>
      {edge ? <div className="toolbar">
        <button type="button" className="primary" disabled={!valid} onClick={() => apply({kind:'set', duration})}>设置延迟</button>
        <button type="button" className="danger" disabled={edge.delay_ms === undefined} onClick={() => apply({kind:'remove'})}>删除延迟</button>
      </div> : <>
        <p className="muted">全部添加只补齐未设置的连线。全部修改更新已有延迟。</p>
        <div className="toolbar">
          <button type="button" className="primary" disabled={!valid || configured === graph.edges.length}
            onClick={() => apply({kind:'add', duration})}>全部添加</button>
          <button type="button" disabled={!valid || !configured} onClick={() => apply({kind:'modify', duration})}>全部修改</button>
          <button type="button" className="danger" disabled={!configured} onClick={() => apply({kind:'remove'})}>全部删除</button>
        </div>
      </>}
    </div>
  </Modal>
}
