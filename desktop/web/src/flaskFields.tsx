import {useState} from 'react'
import {Field} from './forms'
import {str, type Fields} from './model'
import type {ChangeSetting} from './settingsAutosave'

export type FlaskFieldsProps = {settings: Fields; change: ChangeSetting; disabled: boolean}

function NumberSetting({settings, change, disabled, name, label, min, max, optional}: FlaskFieldsProps & {
  name: string; label: string; min: number; max: number; optional?: boolean
}) {
  const [invalid, setInvalid] = useState<string>()
  const range = min + '–' + max
  return <Field label={label}>
    <input type="number" min={min} max={max} step={1} disabled={disabled} required={!optional}
      placeholder={optional ? '留空关闭' : range} title={range + ' 的整数'} aria-invalid={invalid !== undefined}
      value={invalid ?? String(settings[name] ?? '')} onBlur={() => setInvalid(undefined)}
      onChange={({currentTarget: input}) => {
        if (!input.validity.valid) {
          setInvalid(input.value)
          return
        }
        setInvalid(undefined)
        change(name, input.value === '' ? null : input.valueAsNumber)
      }}/>
    {invalid !== undefined && <small role="alert">请输入 {range} 的整数</small>}
  </Field>
}

export function SamplingInterval(props: FlaskFieldsProps) {
  return <NumberSetting {...props} name="flask_interval_ms" label="识别间隔（毫秒）" min={50} max={5000}/>
}

export function FlaskFields({kind, ...props}: FlaskFieldsProps & {kind: 'life' | 'mana'}) {
  const prefix = kind + '_flask_'
  const key = prefix + 'key'
  return <div className="fields">
    <NumberSetting {...props} name={prefix + 'percent'} label="比例 ≤（%）" min={0} max={100} optional/>
    <NumberSetting {...props} name={prefix + 'value'} label="或当前值 ≤" min={0} max={2147483647} optional/>
    <Field label={kind === 'life' ? '生命药剂按键' : '魔力药剂按键'}>
      <select value={str(props.settings[key])} disabled={props.disabled}
        onChange={event => props.change(key, event.target.value)}>
        {['1','2','3','4','5'].map(digit => <option key={digit}>{digit}</option>)}
      </select>
    </Field>
    <NumberSetting {...props} name={prefix + 'cooldown_ms'} label="冷却时间（毫秒）" min={100} max={600000}/>
  </div>
}
