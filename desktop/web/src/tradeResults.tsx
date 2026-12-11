import {invoke} from './bridge'
import {itemTitle, type ListingItem} from './tradeItemPreview'

type Listing = {id: string; amount: number; currency: string; item: ListingItem}
export type PriceResult = {
  status: 'result'; layoutId: string; item: string; league: string; total: number; rows: Listing[]
  hasMore: boolean; morePending?: boolean; moreError?: string
}

function TradeListings({result}: {result: PriceResult}) {
  function sendPreview(rowId?: string, anchor?: number) {
    void invoke('trade.price.preview', {layoutId: result.layoutId, rowId, anchor})
      .catch(error => console.warn('无法显示挂牌物品详情', error))
  }

  function show(row: Listing, element: HTMLElement) {
    const bounds = element.getBoundingClientRect()
    sendPreview(row.id, Math.round(bounds.top + bounds.height / 2))
  }

  return <table className="trade-listings">
    <thead><tr><th scope="col">挂牌价</th><th scope="col">物品名称</th></tr></thead>
    <tbody>{result.rows.map(row => <tr key={row.id}>
      <td>{row.amount} {row.currency}</td>
      <td><button type="button" className="name-button trade-listing-name"
        onMouseEnter={event => show(row, event.currentTarget)} onMouseLeave={() => sendPreview()}
        onFocus={event => show(row, event.currentTarget)} onBlur={() => sendPreview()}>{itemTitle(row.item, result.item)}</button></td>
    </tr>)}</tbody>
  </table>
}

export function TradeResults({result, searchSeason, more, busy, message}: {
  result: PriceResult; searchSeason?: () => void; more(): void; busy: boolean; message: string
}) {
  return <section className="trade-price-results" aria-label="挂牌结果" aria-busy={busy}>
    <h2>挂牌结果</h2>
    <p className="muted">{result.league} · {result.total} 条挂牌</p>
    {result.total === 0 ? <>
      <p className="muted">当前区服和筛选条件没有匹配挂牌。</p>
      {searchSeason && <button className="trade-results-action" type="button" onClick={searchSeason}>查赛季区</button>}
    </> : result.rows.length === 0
      ? <p className="muted">暂无可读取的挂牌价格。</p>
      : <TradeListings key={result.league} result={result}/>}
    {message && <p className="error" role="alert">{message}</p>}
    {result.hasMore && <button className="trade-results-action" type="button" onClick={more} disabled={busy}>
      {result.morePending ? '正在恢复登录…' : busy ? '正在加载…' : '显示更多'}
    </button>}
  </section>
}
