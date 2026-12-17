const bonusColumns = [
  ['rarity', '物品稀有度'], ['currency', '通货'], ['threads', '丝线'], ['maps', '地图'],
] as const
const affixGroups = [{prefix: true, label: '前缀'}, {prefix: false, label: '后缀'}] as const

type Bonuses = Record<typeof bonusColumns[number][0], number | null>
type Affix = {name: string; prefix: boolean; bonuses: Bonuses}
export type MapAnalysis = {status: 'mapAnalysis'; item: string; rows: Affix[]; totals: Bonuses}

function BonusRow({name, bonuses, total = false}: {name: string; bonuses: Bonuses; total?: boolean}) {
  return <tr className={total ? 'map-analysis-total' : undefined}>
    <th scope="row">{name}</th>
    {bonusColumns.map(([stat]) => {
      const value = bonuses[stat]
      return <td key={stat}>{value === null ? '-' : (value > 0 ? '+' : '') + value + '%'}</td>
    })}
  </tr>
}

export function MapAnalysisTable({analysis}: {analysis: MapAnalysis}) {
  return <div className="trade-price-body">
    <div className="map-analysis-list">
      <table className="map-analysis-table" aria-label="地图词缀分析">
        <thead>
          <tr><th scope="col">词缀</th>{bonusColumns.map(([stat, label]) => <th scope="col" key={stat}>{label}</th>)}</tr>
        </thead>
        <tbody>
          <BonusRow name="合计" bonuses={analysis.totals} total/>
        </tbody>
        {affixGroups.map(({prefix, label}) => {
          const rows = analysis.rows.filter(row => row.prefix === prefix)
          if (rows.length === 0) return null
          return <tbody key={label}>
            <tr className="map-analysis-group">
              <th scope="rowgroup" colSpan={bonusColumns.length + 1}>{label}</th>
            </tr>
            {rows.map((row, index) => <BonusRow key={index} name={row.name} bonuses={row.bonuses}/>)}
          </tbody>
        })}
      </table>
    </div>
  </div>
}
