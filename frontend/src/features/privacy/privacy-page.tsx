import { BackLink } from '@/components/back-link'
import { card, PageShell } from '@/components/page'
import { useI18n } from '@/i18n/context'
import type { MessageKey } from '@/i18n/it'
import { Rich } from '@/i18n/parts'
import { cn } from '@/lib/utils'

const link = 'cursor-pointer font-medium text-live underline-offset-4 hover:underline'

/** The privacy notice: the same terms as esse.dev's, for what this site actually collects. */
export default function PrivacyPage() {
  const { t } = useI18n()
  const values = {
    email: (
      <a href="mailto:hello@esse.dev" className={link}>
        hello@esse.dev
      </a>
    ),
    authority: (
      <a href="https://www.garanteprivacy.it" target="_blank" rel="noopener" className={link}>
        {t('privacy.authority')}
      </a>
    ),
  }
  const sections: { title: MessageKey; body: MessageKey[] }[] = [
    { title: 'privacy.who.title', body: ['privacy.who'] },
    { title: 'privacy.stats.title', body: ['privacy.stats.p1', 'privacy.stats.p2'] },
    { title: 'privacy.device.title', body: ['privacy.device'] },
    { title: 'privacy.hosting.title', body: ['privacy.hosting'] },
    { title: 'privacy.rights.title', body: ['privacy.rights'] },
  ]
  return (
    <PageShell title={t('nav.privacy')} intro={t('privacy.intro')} back={<BackLink fallback="laboratorio" />}>
      <article className={cn(card, 'grid max-w-[72ch] gap-5 text-[15px] leading-relaxed text-pretty')}>
        {sections.map((section) => (
          <section key={section.title} className="grid gap-2">
            <h2 className="text-[17px] font-semibold tracking-tight">{t(section.title)}</h2>
            {section.body.map((key) => (
              <p key={key}>
                <Rich text={t(key)} values={values} />
              </p>
            ))}
          </section>
        ))}
      </article>
    </PageShell>
  )
}
