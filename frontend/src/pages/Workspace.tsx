import { useCallback, useEffect, useMemo, useRef, useState, type RefObject } from 'react'
import { GridLayout, useContainerWidth, type Layout } from 'react-grid-layout'
import 'react-grid-layout/css/styles.css'
import { useSaveWorkspace, useWorkspaces, useDeleteWorkspace } from '@/api/hooks'
import { useThemeStore } from '@/store/theme'
import { Button } from '@/components/ui/Button'
import { Select } from '@/components/ui/Select'
import { Card } from '@/components/ui/Card'
import { WorkspaceWidgetBody, WIDGET_CATALOG } from '@/components/widgets/WorkspaceWidgets'
import type { WorkspaceWidget } from '@/api/types'

function defaultWidgets(): WorkspaceWidget[] {
  return [
    { id: 'w1', type: 'strength', x: 0, y: 0, w: 6, h: 6, props: {} },
    { id: 'w2', type: 'quotes', x: 6, y: 0, w: 6, h: 6, props: {} },
  ]
}

export default function Workspace() {
  const workspaces = useWorkspaces()
  const save = useSaveWorkspace()
  const removeWs = useDeleteWorkspace()
  const themeMode = useThemeStore((s) => s.mode)
  const [widgets, setWidgets] = useState<WorkspaceWidget[]>(defaultWidgets)
  const [activeId, setActiveId] = useState<string | null>(null)
  const [wsName, setWsName] = useState('我的工作区')
  const [newType, setNewType] = useState(WIDGET_CATALOG[0].type)
  const [newDraft, setNewDraft] = useState(false)
  const [dirty, setDirty] = useState(false)
  const fileRef = useRef<HTMLInputElement>(null)
  const { width, containerRef } = useContainerWidth()

  const workspaceList = workspaces.data?.data ?? []
  const active = workspaceList.find((w) => w.id === activeId)

  useEffect(() => {
    if (!workspaces.data || newDraft) return
    if (activeId && workspaceList.some((w) => w.id === activeId)) return
    const next = workspaceList.find((w) => w.is_default) ?? workspaceList[0]
    if (next) {
      setActiveId(next.id)
      setWsName(next.name)
      setWidgets(next.layout_json?.widgets ?? defaultWidgets())
      setDirty(false)
    }
  }, [activeId, newDraft, workspaces.data]) // eslint-disable-line react-hooks/exhaustive-deps

  const addWidget = () => {
    const id = `w${Date.now()}`
    setWidgets((prev) => [...prev, { id, type: newType, x: (prev.length * 3) % 12, y: 100, w: 6, h: 5, props: {} }])
    setDirty(true)
  }

  const removeWidget = (id: string) => {
    setWidgets((prev) => prev.filter((w) => w.id !== id))
    setDirty(true)
  }

  const loadWorkspace = (id: string) => {
    const ws = workspaceList.find((w) => w.id === id)
    if (!ws) return
    setActiveId(id)
    setNewDraft(false)
    setWsName(ws.name)
    setWidgets(ws.layout_json?.widgets ?? defaultWidgets())
    setDirty(false)
  }

  const startNew = () => {
    setActiveId(null)
    setNewDraft(true)
    setWsName('我的工作区')
    setWidgets(defaultWidgets())
    setDirty(true)
  }

  const saveMutate = save.mutate
  const handleSave = useCallback(() => {
    saveMutate({
      id: activeId ?? undefined,
      name: wsName,
      layout_mode: themeMode,
      layout_json: { widgets },
    }, {
      onSuccess: (data) => {
        setActiveId(data.data.id)
        setNewDraft(false)
        setDirty(false)
      },
    })
  }, [activeId, saveMutate, themeMode, widgets, wsName])

  // UX_SPEC: save an existing workspace after 2 seconds without changes.
  // New workspaces are created only by the explicit Save action.
  useEffect(() => {
    if (!dirty || !activeId || newDraft || save.isPending) return
    const timer = window.setTimeout(handleSave, 2000)
    return () => window.clearTimeout(timer)
  }, [activeId, dirty, handleSave, newDraft, save.isPending])

  useEffect(() => {
    if (!removeWs.isSuccess) return
    setActiveId(null)
    setNewDraft(true)
    setWsName('我的工作区')
    setWidgets(defaultWidgets())
    setDirty(true)
  }, [removeWs.isSuccess])

  const handleDelete = () => {
    if (!active) return
    removeWs.reset()
    removeWs.mutate(active.id)
  }

  const handleExport = () => {
    const blob = new Blob([JSON.stringify({ name: wsName, widgets }, null, 2)], { type: 'application/json' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = 'workspace-layout.json'
    a.click()
    URL.revokeObjectURL(url)
  }

  const handleImport = (file: File) => {
    const reader = new FileReader()
    reader.onload = () => {
      try {
        const parsed = JSON.parse(String(reader.result))
        const imported: WorkspaceWidget[] = Array.isArray(parsed.widgets) ? parsed.widgets : parsed
        if (Array.isArray(imported)) {
          setWidgets(imported)
          setDirty(true)
        }
      } catch {
        /* invalid JSON ignored */
      }
    }
    reader.readAsText(file)
  }

  const layout: Layout = useMemo(
    () => widgets.map((w) => ({ i: w.id, x: w.x, y: w.y, w: w.w, h: w.h })),
    [widgets],
  )

  const onLayoutChange = (next: Layout) => {
    if (next.every((n) => {
      const w = widgets.find((item) => item.id === n.i)
      return w && w.x === n.x && w.y === n.y && w.w === n.w && w.h === n.h
    })) return
    setWidgets((prev) => prev.map((w) => {
      const l = next.find((n) => n.i === w.id)
      return l ? { ...w, x: l.x, y: l.y, w: l.w, h: l.h } : w
    }))
    setDirty(true)
  }

  return (
    <div className="flex flex-col gap-3">
      <Card bodyClassName="flex-wrap items-center gap-2">
        <Select
          value={activeId ?? ''}
          onChange={(e) => e.target.value ? loadWorkspace(e.target.value) : startNew()}
          options={[
            { value: '', label: '新建工作区' },
            ...workspaceList.map((w) => ({ value: w.id, label: `${w.name}（${w.layout_mode}）` })),
          ]}
          aria-label="选择工作区"
        />
        <input
          value={wsName}
          onChange={(e) => { setWsName(e.target.value); setDirty(true) }}
          className="h-9 w-44 rounded-term border border-line bg-panelAlt px-3 text-sm"
          aria-label="工作区名称"
        />
        <Button variant="primary" onClick={handleSave} disabled={save.isPending || !wsName.trim()}>
          {activeId ? '保存修改' : '保存工作区'}
        </Button>
        <Button onClick={() => { setWidgets(defaultWidgets()); setDirty(true) }}>恢复默认布局</Button>
        <Button onClick={handleExport}>导出 JSON</Button>
        <Button onClick={() => fileRef.current?.click()}>导入 JSON</Button>
        <input
          ref={fileRef}
          type="file"
          accept="application/json"
          className="hidden"
          onChange={(e) => e.target.files?.[0] && handleImport(e.target.files[0])}
        />
        {active ? (
          <Button variant="danger" onClick={handleDelete} disabled={removeWs.isPending}>删除当前工作区</Button>
        ) : null}
        {save.isPending ? <span className="text-xs text-inkMuted">保存中…</span>
          : dirty ? <span className="text-xs text-warm">未保存</span>
          : save.isSuccess ? <span className="text-xs text-up">已保存</span> : null}
      </Card>

      <div className="grid grid-cols-1 gap-3 xl:grid-cols-12">
        <Card title="组件库" className="xl:col-span-3" bodyClassName="gap-2">
          <Select value={newType} onChange={(e) => setNewType(e.target.value)} options={WIDGET_CATALOG.map((c) => ({ value: c.type, label: c.label }))} />
          <Button variant="outline" onClick={addWidget}>添加到布局</Button>
          <ul className="flex flex-col gap-1 text-xs text-ink2">
            {WIDGET_CATALOG.map((c) => (
              <li key={c.type} className="flex items-center gap-2">
                <span className="mono text-inkMuted">{c.type}</span>
                <span>{c.label}</span>
              </li>
            ))}
          </ul>
        </Card>

        <div ref={containerRef as RefObject<HTMLDivElement>} className="xl:col-span-9">
          <GridLayout
            width={width}
            layout={layout}
            gridConfig={{ cols: 12, rowHeight: 40, margin: [8, 8] }}
            dragConfig={{ enabled: true }}
            resizeConfig={{ enabled: true }}
            onLayoutChange={onLayoutChange}
            className="min-h-[420px]"
          >
            {widgets.map((w) => (
              <div key={w.id} className="overflow-hidden rounded-term border border-line bg-panel">
                <header className="flex h-7 items-center gap-2 border-b border-line px-2">
                  <span className="min-w-0 flex-1 truncate text-xs font-medium text-ink">
                    {WIDGET_CATALOG.find((c) => c.type === w.type)?.label ?? w.type}
                  </span>
                  <button onClick={() => removeWidget(w.id)} className="text-xs text-down" aria-label="删除组件">✕</button>
                </header>
                <div className="h-[calc(100%-28px)] overflow-auto p-2">
                  <WorkspaceWidgetBody type={w.type} />
                </div>
              </div>
            ))}
          </GridLayout>
        </div>
      </div>
    </div>
  )
}
