import { useState } from 'react'
import { Keyboard, RotateCcw } from 'lucide-react'
import { Icon, Modal, Tabs, useUI } from './ui'
import { ShortcutEditor, type Bindings } from './Selection'
import { actionFor, assign, defaults, groups, keyPool, type Shortcuts } from './shortcuts'
import type { Sprite } from './model'

type Props = {
  keys: Shortcuts
  change: (next: Shortcuts) => void
  cards: Bindings
  changeCards: (b: Bindings) => void
  page: string
}
export function ShortcutsDialog({ keys, change, cards, changeCards, page }: Props) {
  const { d, t } = useUI()
  const [active, set] = useState(page)
  const palette = d.world.mode === 'tutorial' ? 'basic' : 'world'
  const profile = active === 'build' ? palette : 'actions'
  const current = keys[profile]
  const label = (id: string) => t(id === 'assault' ? 'assaultKey' : id)
  const sections: Record<string, string[]> =
    active === 'build'
      ? groups
      : {
          selectedKeys: [
            'manual',
            'return',
            'cancelOrder',
            'toggleAuto',
            'portZero',
            'multi',
            'assault',
          ],
          gameKeys: ['deck', 'overview', 'help', 'hotkeys'],
        }
  return (
    <Modal title={t('hotkeys')} icon={Keyboard} wide>
      <div className="stack keySettings">
        <Tabs items={['build', 'actionPage', 'shortcuts']} active={active} set={set} />
        {active === 'shortcuts' ? (
          <ShortcutEditor bindings={cards} change={changeCards} />
        ) : (
          <>
            <div className="row wraps">
              <div className="grow">
                <b>
                  {t(
                    active === 'build' ? (palette === 'basic' ? 'basicKeys' : 'worldKeys') : 'actionHint'
                  )}
                </b>
                <p>{t('swapKeys')}</p>
              </div>
              <button className="soft" onClick={() => change({ ...keys, [profile]: defaults[profile] })}>
                <RotateCcw size={15} />
                {t('resetSection')}
              </button>
            </div>
            {Object.entries(sections).map(([name, items]) => (
              <section key={name}>
                <h3>{t(name)}</h3>
                <div className="keyGrid">
                  {items
                    .filter((id) => current[id])
                    .map((id) => (
                      <label key={id} className="row">
                        {active === 'build' && (
                          <Icon name={id === 'miner' ? 'worker' : (id as Sprite)} size={32} />
                        )}
                        <span className="grow">{label(id)}</span>
                        <select
                          aria-label={label(id)}
                          value={current[id]}
                          onChange={(e) =>
                            change({ ...keys, [profile]: assign(current, id, e.target.value) })
                          }
                        >
                          {[...keyPool(profile)].map((code) => {
                            const other = actionFor(current, code)
                            return (
                              <option key={code} value={code}>
                                {code}
                                {other && other !== id ? ' ↔ ' + label(other) : ''}
                              </option>
                            )
                          })}
                        </select>
                      </label>
                    ))}
                </div>
              </section>
            ))}
            {active === 'actionPage' && <p className="subpanel">{t('fixedKeys')}</p>}
          </>
        )}
      </div>
    </Modal>
  )
}
