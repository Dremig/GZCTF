import { Badge, Button, Divider, Group, Loader, Modal, ScrollArea, Stack, Table, Text, TextInput } from '@mantine/core'
import { useModals } from '@mantine/modals'
import { showNotification } from '@mantine/notifications'
import { mdiCheck, mdiKeyVariant, mdiRefresh, mdiStopCircleOutline } from '@mdi/js'
import { Icon } from '@mdi/react'
import dayjs from 'dayjs'
import { FC, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Copyable } from '@Components/KoHCopyable'
import { showErrorMsg } from '@Utils/Shared'
import api, { KoHGameCredentialModel } from '@Api'

interface KoHGameAdminPanelProps {
  gameId: number
  challengeId: number
}

const fmtTime = (value?: number | null) => (value ? dayjs(value).format('L LTS') : '-')

export const KoHGameAdminPanel: FC<KoHGameAdminPanelProps> = ({ gameId, challengeId }) => {
  const { t } = useTranslation()
  const modals = useModals()
  const [busy, setBusy] = useState(false)
  const [credential, setCredential] = useState<KoHGameCredentialModel | null>(null)
  const { data, mutate } = api.edit.useEditKoHGameState(gameId, challengeId, { refreshInterval: 10_000 })

  if (!data) return <Loader size="sm" />

  const runAction = async (action: 'rotate' | 'reset') => {
    setBusy(true)
    try {
      const response =
        action === 'rotate'
          ? await api.edit.editRotateKoHGameReporter(gameId, challengeId)
          : await api.edit.editResetKoHGameRun(gameId, challengeId)
      setCredential(response.data)
      await mutate()
    } catch (e) {
      showErrorMsg(e, t)
    } finally {
      setBusy(false)
    }
  }

  const confirmRunAction = (action: 'rotate' | 'reset') => {
    modals.openConfirmModal({
      title: t(`admin.content.games.koh.game.${action}`),
      children: <Text size="sm">{t(`admin.content.games.koh.game.${action}_confirm`)}</Text>,
      confirmProps: { color: action === 'reset' ? 'red' : 'brand' },
      onConfirm: () => runAction(action),
    })
  }

  const revoke = async () => {
    setBusy(true)
    try {
      await api.edit.editRevokeKoHGameReporter(gameId, challengeId)
      showNotification({
        color: 'teal',
        message: t('admin.notification.games.challenges.updated'),
        icon: <Icon path={mdiCheck} />,
      })
      await mutate()
    } catch (e) {
      showErrorMsg(e, t)
    } finally {
      setBusy(false)
    }
  }

  return (
    <Stack gap="sm">
      <Divider label="KoH Game" labelPosition="left" />
      <Group justify="space-between" align="flex-start" wrap="wrap">
        <Group gap="xs" wrap="wrap">
          {data.currentRun ? (
            <>
              <Badge variant="light" ff="monospace">
                {data.currentRun.runId.slice(0, 8)}
              </Badge>
              <Badge variant="light" tt="none">
                {data.currentRun.resultType} / {data.currentRun.settlement}
              </Badge>
              <Text size="xs" c="dimmed" ff="monospace">
                H={data.currentRun.highPoints} L={data.currentRun.lowPoints} d={data.currentRun.decay}
                {data.currentRun.rankLimit ? ` K=${data.currentRun.rankLimit}` : ''}
              </Text>
              {data.currentRun.reporterRevoked && (
                <Badge color="red">{t('admin.content.games.koh.game.revoked')}</Badge>
              )}
              <Text size="xs" c="dimmed">
                {t('admin.content.games.koh.game.last_report')}: {fmtTime(data.currentRun.lastReportAt)}
              </Text>
            </>
          ) : (
            <Text size="sm" c="dimmed">
              {t('admin.content.games.koh.game.no_run')}
            </Text>
          )}
        </Group>
        <Group gap="xs" wrap="wrap">
          <Button
            size="xs"
            variant="light"
            disabled={busy}
            leftSection={<Icon path={mdiKeyVariant} size={0.8} />}
            onClick={() => confirmRunAction('rotate')}
          >
            {t('admin.content.games.koh.game.rotate')}
          </Button>
          <Button
            size="xs"
            variant="light"
            color="red"
            disabled={busy}
            leftSection={<Icon path={mdiRefresh} size={0.8} />}
            onClick={() => confirmRunAction('reset')}
          >
            {t('admin.content.games.koh.game.reset')}
          </Button>
          <Button
            size="xs"
            variant="subtle"
            color="red"
            disabled={busy || !data.currentRun || data.currentRun.reporterRevoked}
            leftSection={<Icon path={mdiStopCircleOutline} size={0.8} />}
            onClick={revoke}
          >
            {t('admin.content.games.koh.game.revoke')}
          </Button>
        </Group>
      </Group>

      {data.currentRun?.containerEntry && (
        <Group gap="xs">
          <Text size="xs" c="dimmed">
            {t('admin.content.games.koh.endpoint')}:
          </Text>
          <Copyable value={data.currentRun.containerEntry} tooltip={t('game.content.koh.copy_target')} />
        </Group>
      )}

      <ScrollArea type="auto" maw="100%">
        <Table verticalSpacing="xs" horizontalSpacing="sm" highlightOnHover>
          <Table.Thead>
            <Table.Tr>
              <Table.Th>{t('admin.content.games.koh.game.round')}</Table.Th>
              <Table.Th>{t('admin.content.games.koh.game.revision')}</Table.Th>
              <Table.Th>{t('admin.content.games.koh.game.effective')}</Table.Th>
              <Table.Th>{t('admin.content.games.koh.game.accepted_at')}</Table.Th>
              <Table.Th>{t('admin.content.games.koh.game.results')}</Table.Th>
            </Table.Tr>
          </Table.Thead>
          <Table.Tbody>
            {data.reports.map((report) => (
              <Table.Tr key={`${report.roundId}-${report.revision}`}>
                <Table.Td ff="monospace">{report.roundId}</Table.Td>
                <Table.Td>{report.revision}</Table.Td>
                <Table.Td>
                  <Badge size="sm" color={report.effective ? 'teal' : 'gray'} variant="light">
                    {report.effective ? t('admin.content.games.koh.game.effective') : '-'}
                  </Badge>
                </Table.Td>
                <Table.Td>{fmtTime(report.acceptedAt)}</Table.Td>
                <Table.Td>
                  <Text size="xs" ff="monospace" truncate maw="28rem">
                    {report.results.map((r) => `${r.participationId}:${r.points}`).join(', ') || '-'}
                  </Text>
                </Table.Td>
              </Table.Tr>
            ))}
          </Table.Tbody>
        </Table>
      </ScrollArea>

      <Modal
        opened={!!credential}
        onClose={() => setCredential(null)}
        title={t('admin.content.games.koh.game.credential')}
      >
        {credential && (
          <Stack gap="sm">
            <TextInput label="runId" value={credential.runId} readOnly />
            <TextInput label="reporterToken" value={credential.reporterToken} readOnly />
            <Copyable value={credential.reporterToken} tooltip={t('admin.content.games.koh.game.copy_credential')} />
          </Stack>
        )}
      </Modal>
    </Stack>
  )
}
