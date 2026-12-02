import { ActionIcon, Alert, Badge, Group, Loader, Stack, Text, Tooltip } from '@mantine/core'
import { mdiAlertCircleOutline, mdiCrown, mdiOpenInNew } from '@mdi/js'
import { Icon } from '@mdi/react'
import dayjs from 'dayjs'
import { FC } from 'react'
import { useTranslation } from 'react-i18next'
import { Copyable } from '@Components/KoHCopyable'
import { getProxyUrl } from '@Utils/Shared'
import api from '@Api'

interface KoHGameChallengePanelProps {
  gameId: number
  challengeId: number
}

const fmtPoints = (value: number) => value.toLocaleString('en-US', { maximumFractionDigits: 4, useGrouping: false })

export const KoHGameChallengePanel: FC<KoHGameChallengePanelProps> = ({ gameId, challengeId }) => {
  const { t } = useTranslation()
  const { data } = api.game.useGameKoHGameChallenge(gameId, challengeId, { refreshInterval: 10_000 })

  if (!data) {
    return (
      <Group justify="center" py="md">
        <Loader size="sm" />
      </Group>
    )
  }

  const isProxy = !!data.entry && data.entry.length === 36 && !data.entry.includes(':')
  return (
    <Stack gap="sm">
      <Group justify="space-between" wrap="nowrap">
        <Group gap="xs" wrap="nowrap">
          <Icon path={mdiCrown} size={0.7} color="var(--mantine-color-violet-6)" />
          <Text fw="bold" size="sm">
            KoH Game
          </Text>
          <Badge size="sm" variant="light" tt="none">
            {data.resultType ?? '-'} / {data.settlement ?? '-'}
          </Badge>
        </Group>
        <Text fw="bold" size="sm" ff="monospace">
          {fmtPoints(data.score ?? 0)} pts
        </Text>
      </Group>

      {data.entry ? (
        <Group gap={6} wrap="nowrap">
          <Text size="xs" c="dimmed">
            {t('game.content.koh.target')}:
          </Text>
          <Copyable
            value={isProxy ? getProxyUrl(data.entry, false) : data.entry}
            tooltip={t('game.content.koh.copy_target')}
          />
          {!isProxy && (
            <Tooltip label={t('challenge.content.instance.open.web')}>
              <ActionIcon
                component="a"
                href={`http://${data.entry}`}
                target="_blank"
                rel="noreferrer"
                size="sm"
                variant="subtle"
              >
                <Icon path={mdiOpenInNew} size={0.75} />
              </ActionIcon>
            </Tooltip>
          )}
        </Group>
      ) : (
        <Alert icon={<Icon path={mdiAlertCircleOutline} size={0.9} />} color="orange" variant="light" p="xs">
          <Text size="xs">{t('game.content.koh.game.no_container')}</Text>
        </Alert>
      )}

      <Group gap={6} wrap="nowrap">
        <Text size="xs" c="dimmed" style={{ whiteSpace: 'nowrap' }}>
          {t('game.content.koh.your_token')}:
        </Text>
        <Copyable value={data.teamToken} tooltip={t('game.content.koh.copy_token')} />
      </Group>

      <Group justify="space-between">
        <Text size="xs" c="dimmed">
          {t('game.content.koh.game.last_report', {
            time: data.lastReportAt ? dayjs(data.lastReportAt).format('L LTS') : '-',
          })}
        </Text>
      </Group>
    </Stack>
  )
}
