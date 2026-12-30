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
  duel,
}: {
  duel: boolean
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
        <strong>{t(duel ? 'duel' : 'teamPlay')}</strong>
        <p>{t(duel ? 'duelGuest' : 'guestInfo')}</p>
        <label>
          {t('invite')}
          <input
            autoComplete="off"
            autoCapitalize="characters"
            maxLength={24}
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

function destination(input: string) {
  const addr = input.trim()
  if (!addr || /[\\?#@\s]/.test(addr)) return
  try {
    const url = new URL(addr.includes('://') ? addr : 'https://' + addr)
    if (url.pathname !== '/' || url.username || url.password) return
    const lan =
      /^(127\.0\.0\.1$|10\.|192\.168\.|172\.(1[6-9]|2\d|3[01])\.)/.test(url.hostname) &&
      /^\d+\.\d+\.\d+\.\d+$/.test(url.hostname)
    if (url.protocol === 'https:' || (url.protocol === 'http:' && lan)) return url.href
  } catch {
    return
  }
}

type Transport = 'lan' | 'tls' | 'proxy'
export function Coop() {
  const { t, send, d, notify } = useUI()
  const [ips, setIps] = useState<string[]>([])
  const [ip, select] = useState('')
  const [transport, setTransport] = useState<Transport>()
  const [port, setPort] = useState('8443')
  const [endpoint, setEndpoint] = useState('')
  const [joining, setJoining] = useState(false)
  const [address, setAddress] = useState('')
  const lan = d.lan
  const duel = d.world.mode === 'duel'
  const online = transport !== 'lan'
  const proxy = transport === 'proxy'
  async function begin(method: Transport) {
    try {
      const { addresses } = await interfaces()
      setIps(addresses)
      select(addresses[0])
      setTransport(method)
    } catch (e) {
      notify(t((e as Error).message), true)
    }
  }

  if (!lan) return null
  if (lan.guest)
    return (
      <div className="stack">
        <strong>{t(duel ? 'duel' : 'guest')}</strong>
        <p>{t(duel ? 'duelGuest' : 'guestInfo')}</p>
      </div>
    )
  if (!lan.active && !transport) {
    const href = destination(address)
    return (
      <div className="stack network">
        <div className="row wraps">
          <button className="soft grow" onClick={() => begin('lan')}>
            <UsersRound size={17} />
            {t(duel ? 'duelLan' : 'coop')}
          </button>
          <button className="soft grow" onClick={() => begin('tls')}>
            <Radio size={17} />
            {t('internet')}
          </button>
          <button className="soft grow" onClick={() => setJoining(!joining)}>
            {t('openInvite')}
          </button>
        </div>
        {joining && (
          <div className="subpanel stack">
            <label>
              {t('inviteAddress')}
              <input
                value={address}
                autoComplete="off"
                onChange={(e) => setAddress(e.target.value)}
                placeholder="https://play.example.org:8443/"
              />
            </label>
            <small>{t('openInviteInfo')}</small>
            <button
              className="primary"
              disabled={!href}
              onClick={() => href && window.open(href, '_blank', 'noopener,noreferrer')}
            >
              {t('openRoom')}
            </button>
          </div>
        )}
      </div>
    )
  }
  const possible = d.world.mode !== 'tutorial' && ['playing', 'endless'].includes(d.world.state)
  return (
    <div className="stack subpanel coop">
      <strong className="row">
        <Radio size={18} />
        {t(duel ? 'duel' : 'teamPlay')} ·{' '}
        {t((lan.active ? lan.internet : online) ? 'internet' : 'privateLan')}
      </strong>
      {lan.active ? (
        <>
          <p>{t(lan.joined ? 'guestHere' : lan.code ? 'shareInvite' : 'guestAway')}</p>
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
          <button
            className="soft"
            onClick={async () => {
              if (await send({ op: 'lanStop' })) setTransport(undefined)
            }}
          >
            {t('lanStop')}
          </button>
        </>
      ) : (
        <>
          {!possible ? (
            <p>{t('lanWorld')}</p>
          ) : (
            <>
              <p>
                {t(duel ? 'duelHost' : 'teamHost')} {t(online ? 'internetInfo' : 'lanInfo')}
              </p>
              {online && (
                <>
                  <label>
                    {t('httpsMode')}
                    <select
                      value={transport}
                      onChange={(e) => setTransport(e.target.value as Transport)}
                    >
                      <option value="tls">{t('directTls')}</option>
                      <option value="proxy">{t('tlsProxy')}</option>
                    </select>
                  </label>
                  <small>{t(proxy ? 'proxyInfo' : 'tlsInfo')}</small>
                  <label>
                    {t('publicEndpoint')}
                    <input
                      value={endpoint}
                      onChange={(e) => setEndpoint(e.target.value.trim())}
                      spellCheck={false}
                      placeholder="play.example.org:8443"
                    />
                  </label>
                  <label>
                    {t('listenPort')}
                    <input
                      type="number"
                      min={1}
                      max={65535}
                      value={port}
                      onChange={(e) => setPort(e.target.value)}
                    />
                  </label>
                </>
              )}
              {!proxy && (
                <label>
                  {t(online ? 'bindIP' : 'lanIP')}
                  <input
                    list="lan-interfaces"
                    value={ip}
                    spellCheck={false}
                    onChange={(e) => select(e.target.value.trim())}
                  />
                  <datalist id="lan-interfaces">
                    {ips.map((s) => (
                      <option key={s} value={s} />
                    ))}
                  </datalist>
                </label>
              )}
              {ip === '127.0.0.1' && !proxy && <small>{t(online ? 'loopbackTls' : 'samePC')}</small>}
              <button
                className="primary"
                disabled={(!proxy && !ip) || (online && (!endpoint || !port))}
                onClick={() =>
                  send({
                    op: 'lanStart',
                    ip: proxy ? '127.0.0.1' : ip,
                    transport,
                    ...(online ? { endpoint, port: Number(port) } : {}),
                  })
                }
              >
                {t('lanStart')}
              </button>
            </>
          )}
          <button className="inline" onClick={() => setTransport(undefined)}>
            {t('cancel')}
          </button>
        </>
      )}
    </div>
  )
}
