import {useEffect, useRef, useState} from 'react'
import type {DdsImage} from './ddsPreview'
import {Modal} from './forms'
import {pickResourceDestination, saveResourceBytes} from './resourceFile'
import {resourceName} from './resourceIndexModel'
import {ResourceTablePreview} from './resourceTablePreview'
import {useResourceFile} from './useResourceFile'

const numbers = new Intl.NumberFormat('zh-CN')

function TexturePreview({image, name}: {image: DdsImage; name: string}) {
  const ref = useRef<HTMLCanvasElement>(null)
  useEffect(() => {
    ref.current?.getContext('2d')?.putImageData(new ImageData(image.pixels, image.width, image.height), 0, 0)
  }, [image])
  return <figure className="resource-preview">
    <canvas ref={ref} width={image.width} height={image.height} role="img" aria-label={name}/>
    <figcaption className="muted">{image.width} × {image.height} 像素</figcaption>
  </figure>
}

function BitmapPreview({bytes, mime, name}: {bytes: ArrayBuffer; mime: string; name: string}) {
  const [url, setUrl] = useState<string>()
  const [invalid, setInvalid] = useState(false)
  useEffect(() => {
    const objectUrl = URL.createObjectURL(new Blob([bytes], {type:mime}))
    setUrl(objectUrl)
    return () => URL.revokeObjectURL(objectUrl)
  }, [bytes, mime])
  if (invalid) return <p className="muted">无法解码此图片。</p>
  return url && <figure className="resource-preview"><img src={url} alt={name} onError={() => setInvalid(true)}/></figure>
}

export function ResourceDetails({worker, indexId, path, close}: {
  worker: Worker; indexId: string; path: string; close: () => void
}) {
  const state = useResourceFile(worker, indexId, path)
  const [saving, setSaving] = useState(false)
  const [status, setStatus] = useState<{message: string; failed?: boolean}>()
  const name = resourceName(path)

  async function save() {
    if (state.kind !== 'ready' || saving) return
    setSaving(true)
    setStatus(undefined)
    try {
      const destination = await pickResourceDestination(name)
      await saveResourceBytes(destination, state.file.bytes)
      setStatus({message:'已导出 ' + destination.name})
    } catch (value) {
      if (!(value instanceof DOMException && value.name === 'AbortError')) {
        setStatus({message:value instanceof Error ? value.message : String(value), failed:true})
      }
    } finally {
      setSaving(false)
    }
  }

  const table = state.kind === 'ready' && state.file.preview.kind === 'table'
  return <Modal title="资源详情" close={close} large={table}>
    <div className={table ? 'stack resource-data-details' : 'stack'}>
      <p className="resource-path">{path}</p>
      {state.kind === 'loading' && <p className="muted" role="status">正在解包资源…</p>}
      {state.kind === 'error' && <p className="error" role="alert">{state.message}</p>}
      {state.kind === 'ready' && <>
        {state.file.preview.kind === 'pixels' && <TexturePreview image={state.file.preview.image} name={name}/>}
        {state.file.preview.kind === 'image' && <BitmapPreview bytes={state.file.bytes} mime={state.file.preview.mime} name={name}/>}
        {state.file.preview.kind === 'table' && <ResourceTablePreview worker={worker} indexId={indexId}
          path={path} info={state.file.preview.info} bytes={state.file.bytes}/>}
        {state.file.preview.kind === 'unavailable' && <p className="muted">{state.file.preview.message}</p>}
        <div className="toolbar resource-export">
          <span className="muted">{numbers.format(state.file.bytes.byteLength)} 字节</span>
          <button type="button" className="primary" disabled={saving} onClick={() => void save()}>
            {saving ? '正在导出…' : '导出原文件'}
          </button>
        </div>
      </>}
      {status && <p className={status.failed ? 'error' : 'muted'} role={status.failed ? 'alert' : 'status'}>{status.message}</p>}
    </div>
  </Modal>
}
