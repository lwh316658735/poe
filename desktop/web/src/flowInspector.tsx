import {isTerminal, portLabel, portLocked, removedNodeLabel, visibleOutputPorts} from './flowGraph'
import {Check, Field, StepFields} from './forms'
import {flowInputLabels, flowInputPort, isFlowInputPort, str, type FlowGraph, type FlowInputPort, type FlowNode, type Task} from './model'

function LoopReference({node, graph, labels, update}: {
  node: FlowNode; graph: FlowGraph; labels: ReadonlyMap<string, string>; update: (node: FlowNode) => void;
}) {
  return <Field label="退出哪个循环"><select value={str(node.step.params.loop_id)} onChange={event => update({...node,
    step:{...node.step, params:{...node.step.params, loop_id:event.target.value}}})}>
    <option value="">请选择节点</option>
    {graph.nodes.map((entry, index) => entry.step.type === 'loop_start' && <option key={entry.id} value={entry.id}>
      {index + 1}. {labels.get(entry.id)}</option>)}
  </select></Field>
}

export function FlowInspector({node, graph, labels, update, connect, items, tasks, expectedResolution}: {
  node: FlowNode; graph: FlowGraph; labels: ReadonlyMap<string, string>; update: (node: FlowNode) => void;
  connect: (port: string, to: string, input?: FlowInputPort) => void; items: string[]; tasks: Task[];
  expectedResolution?: string;
}) {
  const {type, enabled, params} = node.step
  const removed = removedNodeLabel(type)
  const canDisable = type !== 'start' && !isTerminal(type) && !removed
  const loopBreak = type === 'loop_break'
  const targets = new Map(graph.edges.filter(edge => edge.from === node.id).map(edge => [edge.port, edge]))
  const ports = visibleOutputPorts(node, targets)
  return <div className="stack" key={node.id}>
    <h3>{labels.get(node.id)}</h3>
    {removed && <p className="notice">{type === 'rarity_switch'
      ? '待替换。请从「物品检测」的稀有度出口连接各分支，然后删除此节点。'
      : '待替换。请添加「移动到起始位置」或「移动单元格」，重新连接流程并删除旧节点。'}</p>}
    {canDisable && <Check label="启用节点" checked={enabled !== false} change={value => update({...node, step:{...node.step, enabled:value}})}/>}
    {loopBreak && <LoopReference node={node} graph={graph} labels={labels} update={update}/>}
    {canDisable && !loopBreak && type !== 'item_detection_branch_start' && type !== 'continue' && <StepFields type={type} params={params}
      items={items} tasks={tasks} expectedResolution={expectedResolution}
      change={value => update({...node, step:{...node.step, params:value}})}/>}
    {params.legacy_empty === true && <button type="button" onClick={() => update({...node,
      step:{...node.step, params:{...params, legacy_empty:false}}})}>启用旧版跳过的空流程</button>}
    {ports.length > 0 && <div className="flow-routing stack">
      <h3>出口连线</h3>
      {ports.map(port => {
        const edge = targets.get(port)
        const locked = portLocked(node, port, targets)
        return <div className={edge ? 'fields' : undefined} key={port}>
          <Field label={`${portLabel(node, port)}${locked ? '（停用）' : ''}`}>
            <select value={edge?.to ?? ''} disabled={locked && !edge} onChange={event => connect(port, event.target.value)}>
              <option value="">未连接</option>
              {graph.nodes.map((entry, index) => entry.step.type !== 'start' && <option key={entry.id} value={entry.id} disabled={locked}>
                {index + 1}. {labels.get(entry.id)}</option>)}
            </select>
          </Field>
          {edge && <Field label="接入位置">
            <select value={flowInputPort(edge.target_port)} disabled={locked} onChange={event => {
              const input = event.target.value
              if (isFlowInputPort(input)) connect(port, edge.to, input)
            }}>
              {Object.entries(flowInputLabels).map(([input, label]) => <option key={input} value={input}>{label}</option>)}
            </select>
          </Field>}
        </div>
      })}
    </div>}
  </div>
}
