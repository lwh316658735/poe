import {useEffect, useRef, useState} from 'react'
import {normalizeResourceSearch, resourceName, resourcePageSize, type ResourceListing} from './resourceIndexModel'
import {ResourceDetails} from './resourceDetails'
import {ResourceOptimizationSettings} from './resourceOptimizationSettings'
import type {OptimizationPanel} from './resourceOptimizationPanels'
import type {ResourceIndexRequest, ResourceIndexResponse} from './resourceIndexWorker'
import type {ChangeSetting} from './settingsAutosave'
import {useResourceIndex} from './useResourceIndex'
import './gameResources.css'

const statuses = {choose:'正在选择游戏目录…', read:'正在读取资源索引…', parse:'正在解析资源目录…'}
const searchDelayMs = 160
const numberFormat = new Intl.NumberFormat('zh-CN')

export function GameResourcesPage({savedDirectory, change, report}: {
  savedDirectory: string; change: ChangeSetting; report: (error: unknown) => void
}) {
  const {directory, opened, stage, error, canceled, open, cancel} = useResourceIndex(savedDirectory, change, report)
  const [view, setView] = useState<'optimization' | 'browser'>('optimization')
  const [optimizationPanel, setOptimizationPanel] = useState<OptimizationPanel>('display')
  const [cameraBusy, setCameraBusy] = useState(false)
  const [optimizationMessage, setOptimizationMessage] = useState('')
  const loadedSavedDirectory = useRef(false)
  useEffect(() => {
    if (!savedDirectory || loadedSavedDirectory.current) return
    loadedSavedDirectory.current = true
    if (!opened && !stage) open('reload')
  }, [savedDirectory, opened, stage])
  return <div className="stack page-content game-resources-page">
    <div className="section-heading">
      <h2>游戏优化</h2>
      <div className="toolbar">
        <button type="button" className={view === 'optimization' && directory ? undefined : 'primary'} disabled={!!stage || cameraBusy}
          onClick={() => open('choose')}>选择游戏目录</button>
        {directory && <button type="button" disabled={!!stage || cameraBusy} onClick={() => open('reload')}>重新加载</button>}
        {stage && stage !== 'choose' && <button type="button" onClick={cancel}>取消加载</button>}
      </div>
    </div>
    {directory && <p className="muted resource-path">{directory}</p>}
    {error && <p className="error" role="alert">{error}</p>}
    {stage && <p className="muted" role="status">{statuses[stage]}</p>}
    {canceled && <p className="muted" role="status">已取消加载。</p>}
    {!stage && optimizationMessage && <p className="muted" role="status">{optimizationMessage}</p>}
    {!directory && !stage && !error && <p className="muted">请选择包含 Bundles2 的流放之路游戏目录。</p>}
    {opened && <nav className="toolbar resource-optimization-navigation" aria-label="游戏优化功能">
      <button type="button" aria-current={view === 'optimization' ? 'page' : undefined} disabled={cameraBusy}
        onClick={() => setView('optimization')}>优化设置</button>
      <button type="button" className="quiet" aria-current={view === 'browser' ? 'page' : undefined} disabled={cameraBusy}
        onClick={() => setView('browser')}>资源浏览</button>
    </nav>}
    {opened && view === 'optimization' && <ResourceOptimizationSettings {...opened} busy={setCameraBusy}
      panel={optimizationPanel} selectPanel={setOptimizationPanel} changed={message => {
        setOptimizationMessage(message ?? '')
        open('reload')
      }}/>}
    {opened && view === 'browser' && <ResourceBrowser key={opened.indexId} {...opened}/>}
  </div>
}

function Breadcrumbs({directory, navigate}: {directory: string; navigate: (directory: string) => void}) {
  const segments = directory ? directory.split('/') : []
  return <nav aria-label="资源目录" className="toolbar resource-breadcrumbs">
    <button type="button" className="quiet" aria-current={directory ? undefined : 'location'}
      onClick={() => navigate('')}>根目录</button>
    {segments.map((name, index) => {
      const path = segments.slice(0, index + 1).join('/')
      return <span key={path} className="toolbar">
        <span aria-hidden="true">/</span>
        <button type="button" className="quiet" aria-current={path === directory ? 'location' : undefined}
          onClick={() => navigate(path)}>{name}</button>
      </span>
    })}
  </nav>
}

function useResourceListing(worker: Worker, directory: string, page: number, query: string) {
  const sequence = useRef(0)
  const [listing, setListing] = useState<ResourceListing>()
  const [error, setError] = useState('')
  useEffect(() => {
    const id = ++sequence.current
    setListing(undefined)
    setError('')
    function receive({data}: MessageEvent<ResourceIndexResponse>) {
      if (data.kind === 'listing' && data.id === id) setListing(data.result)
      if (data.kind === 'error' && data.id === id) setError(data.message)
    }
    worker.addEventListener('message', receive)
    const request: ResourceIndexRequest = {kind:'list', id, directory, page, search:query}
    const timer = window.setTimeout(() => worker.postMessage(request), query ? searchDelayMs : 0)
    return () => {
      window.clearTimeout(timer)
      worker.removeEventListener('message', receive)
    }
  }, [worker, directory, page, query])
  return {listing, error}
}

function ResourceBrowser({worker, fileCount, indexId}: {worker: Worker; fileCount: number; indexId: string}) {
  const [directory, setDirectory] = useState('')
  const [page, setPage] = useState(0)
  const [search, setSearch] = useState('')
  const [selected, setSelected] = useState<string>()
  const query = normalizeResourceSearch(search)
  const {listing, error} = useResourceListing(worker, directory, page, query)
  const pageCount = Math.max(1, Math.ceil((listing?.total ?? 0) / resourcePageSize))

  function navigate(path: string) {
    setDirectory(path)
    setPage(0)
    setSearch('')
  }

  return <section className="stack" aria-label="资源列表">
    <div className="toolbar">
      <input className="resource-search" type="search" aria-label="搜索资源" placeholder="搜索文件名或路径"
        value={search} onChange={event => setSearch(event.target.value)}/>
      <span className="muted">{numberFormat.format(fileCount)} 个资源文件</span>
    </div>
    {!query && <Breadcrumbs directory={directory} navigate={navigate}/>}
    {error && <p className="error" role="alert">{error}</p>}
    {!error && <ListingStatus listing={listing} searching={!!query}/>}
    {listing && listing.entries.length > 0 && <ul className="sheet resource-list" aria-label={query ? '搜索结果' : '目录内容'}>
      {listing.entries.map(({kind, path}, index) => <li key={`${kind}:${path}:${index}`}>
        <span className="muted">{kind === 'directory' ? '文件夹' : '文件'}</span>
        <button type="button" className="quiet resource-path" title={path}
          onClick={() => kind === 'directory' ? navigate(path) : setSelected(path)}>{query ? path : resourceName(path)}</button>
      </li>)}
    </ul>}
    {!query && pageCount > 1 && <div className="toolbar" aria-label="目录分页">
      <button type="button" disabled={page === 0} onClick={() => setPage(page - 1)}>上一页</button>
      <span className="muted">第 {page + 1} / {pageCount} 页</span>
      <button type="button" disabled={page + 1 >= pageCount} onClick={() => setPage(page + 1)}>下一页</button>
    </div>}
    {selected && <ResourceDetails key={selected} worker={worker} indexId={indexId} path={selected}
      close={() => setSelected(undefined)}/>}
  </section>
}

function ListingStatus({listing, searching}: {listing?: ResourceListing; searching: boolean}) {
  if (!listing) return <p className="muted" role="status">{searching ? '正在搜索…' : '正在读取目录…'}</p>
  if (!listing.total) return <p className="muted" role="status">{searching ? '没有匹配的资源。' : '此目录为空。'}</p>
  if (listing.overflow) return <p className="muted" role="status">仅显示前 {resourcePageSize} 个结果，请缩小搜索范围。</p>
  if (searching) return <p className="muted" role="status">找到 {listing.total} 个资源。</p>
  return null
}
