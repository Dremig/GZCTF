import { Alert, Badge, Group, Loader, Stack, Text } from '@mantine/core'
import { mdiAlertCircleOutline, mdiCrown } from '@mdi/js'
import { Icon } from '@mdi/react'
import dayjs from 'dayjs'
import { FC } from 'react'
import { useTranslation } from 'react-i18next'
import { InstanceEntry } from '@Components/InstanceEntry'
import { Copyable } from '@Components/KoHCopyable'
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
        <InstanceEntry label="KoH Game" context={{ instanceEntry: data.entry }} hideActions />
      ) : (
        <Alert icon={<Icon path={mdiAlertCircleOutline} size={0.9} />} color="orange" variant="light" p="xs">
          <Text size="xs">{t('game.content.koh.game.no_container')}</Text>
        </Alert>
      )}

      <Group gap={6} wrap="nowrap">
        <Text size="xs" c="dimmed" style={{ whiteSpace: 'nowrap' }}>
          {t('game.content.koh.your_token')}:
        </Text>
        <Copyable value={data.teamToken} tooltip={t('game.content.koh.game.copy_token')} />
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
