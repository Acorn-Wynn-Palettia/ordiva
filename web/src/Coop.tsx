import { useState } from 'react'
import { UsersRound, Radio } from 'lucide-react'
import { useUI } from './ui'
import { interfaces, join } from './transport'
import type { T, Lang } from './i18n'

export function Join({
  t,
  lang,
  language,
  ready,
}: {
  t: T
  lang: Lang
  language: (l: Lang) => void
  ready: () => void
}) {
  const [code, setCode] = useState('')
  const [error, fail] = useState('')
  const [pending, wait] = useState(false)
  return (
    <div className="loading">
      <img src="./isle.svg" alt="" />
      <span className="brand">Ordiva</span>
      <form
        className="surface stack joinBox"
        onSubmit={async (e) => {
          e.preventDefault()
          if (!code.trim() || pending) return
          wait(true)
          try {
            await join(code.trim())
            ready()
          } catch (e) {
            fail((e as Error).message)
            wait(false)
          }
        }}
      >
        <strong>{t('coop')}</strong>
        <p>{t('guestInfo')}</p>
        <label>
          {t('invite')}
          <input
            autoComplete="off"
            autoCapitalize="characters"
            maxLength={16}
            value={code}
            onChange={(e) => setCode(e.target.value)}
          />
        </label>
        {error && (
          <p className="danger" role="alert">
            {t(error)}
          </p>
        )}
        <button className="primary" disabled={pending || !code.trim()}>
          <UsersRound size={18} />
          {t('join')}
        </button>
        <button type="button" className="inline" onClick={() => language(lang === 'zh' ? 'en' : 'zh')}>
          {lang === 'zh' ? 'English' : '中文'}
        </button>
      </form>
    </div>
  )
}

export function Coop() {
  const { t, send, d, notify } = useUI()
  const [ips, setIps] = useState<string[]>()
  const [ip, select] = useState('')
  const lan = d.lan
  if (!lan) return null
  if (lan.guest)
    return (
      <div className="stack">
        <strong>{t('guest')}</strong>
        <p>{t('guestInfo')}</p>
      </div>
    )
  if (!lan.active && !ips)
    return (
      <button
        className="soft"
        onClick={async () => {
          try {
            const { addresses } = await interfaces()
            setIps(addresses)
            select(addresses[0])
          } catch (e) {
            notify(t((e as Error).message), true)
          }
        }}
      >
        <UsersRound size={17} />
        {t('coop')}
      </button>
    )
  const possible = d.world.mode !== 'tutorial' && ['playing', 'endless'].includes(d.world.state)
  return (
    <div className="stack subpanel coop">
      <strong className="row">
        <Radio size={18} />
        {t('coop')}
      </strong>
      {lan.active ? (
        <>
          <p>{t(lan.joined ? 'guestHere' : 'shareInvite')}</p>
          {lan.code && (
            <div className="stack inviteDetails">
              <span>
                {t('lanLink')} <b className="lanLink">{lan.url}</b>
              </span>
              <span>
                {t('invite')} <b className="inviteCode">{lan.code}</b>
              </span>
            </div>
          )}
          <button className="soft" onClick={() => send({ op: 'lanStop' })}>
            {t('lanStop')}
          </button>
        </>
      ) : (
        <>
          {!possible ? (
            <p>{t('lanWorld')}</p>
          ) : (
            <>
              <p>{t('lanInfo')}</p>
              <label>
                {t('lanIP')}
                <input
                  list="lan-interfaces"
                  value={ip}
                  spellCheck={false}
                  onChange={(e) => select(e.target.value.trim())}
                />
                <datalist id="lan-interfaces">
                  {ips?.map((s) => (
                    <option key={s} value={s} />
                  ))}
                </datalist>
              </label>
              {ip === '127.0.0.1' && <small>{t('samePC')}</small>}
              <button className="primary" disabled={!ip} onClick={() => send({ op: 'lanStart', ip })}>
                {t('lanStart')}
              </button>
            </>
          )}
          <button className="inline" onClick={() => setIps(undefined)}>
            {t('cancel')}
          </button>
        </>
      )}
    </div>
  )
}
