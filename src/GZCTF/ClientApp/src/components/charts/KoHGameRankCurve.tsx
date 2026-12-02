import { useMantineColorScheme, useMantineTheme } from '@mantine/core'
import type { EChartsOption } from 'echarts'
import { FC, useMemo } from 'react'
import { useTranslation } from 'react-i18next'
import { EchartsContainer } from '@Components/charts/EchartsContainer'

interface KoHGameRankCurveProps {
  highPoints: number
  lowPoints: number
  decay: number
  rankLimit: number
}

export const KoHGameRankCurve: FC<KoHGameRankCurveProps> = ({ highPoints, lowPoints, decay, rankLimit }) => {
  const { t } = useTranslation()
  const theme = useMantineTheme()
  const { colorScheme } = useMantineColorScheme()
  const primaryColors = theme.colors[theme.primaryColor]
  const color = primaryColors[colorScheme === 'dark' ? 8 : 6]

  const option: EChartsOption = useMemo(() => {
    const high = Math.max(0, highPoints || 0)
    const low = Math.min(high, Math.max(0, lowPoints || 0))
    const ratio = Math.min(1, Math.max(0, decay || 0))
    const limit = Math.max(0, Math.floor(rankLimit || 0))
    const maxRank = Math.max(10, Math.min(50, limit > 0 ? limit + 2 : 20))
    const pointsAt = (rank: number) =>
      rank === 1 ? high : limit > 0 && rank > limit ? 0 : low + (high - low) * ratio ** (rank - 1)
    const plotData = Array.from({ length: maxRank }, (_, index) => {
      const rank = index + 1
      return [rank, Number(pointsAt(rank).toFixed(4))]
    })
    const yMax = Math.max(1, high * 1.1)
    const markLines = [
      {
        yAxis: low,
        label: { formatter: `L: ${low}`, position: 'insideEndTop' as const },
        lineStyle: { type: 'dashed' as const },
      },
      ...(limit > 0
        ? [
            {
              xAxis: limit,
              label: { formatter: `K: ${limit}`, position: 'insideEndTop' as const },
              lineStyle: { type: 'dashed' as const },
            },
          ]
        : []),
    ]

    return {
      animation: false,
      backgroundColor: 'transparent',
      grid: { top: 35, left: 55, right: 35, bottom: 35 },
      tooltip: {
        trigger: 'axis',
        valueFormatter: (value) => Number(value).toFixed(4),
      },
      xAxis: {
        type: 'value',
        name: t('admin.content.games.challenges.koh_game.rank'),
        min: 1,
        max: maxRank,
        minInterval: 1,
        maxInterval: 1,
      },
      yAxis: {
        type: 'value',
        name: t('admin.content.games.challenges.koh_game.points'),
        min: 0,
        max: yMax,
      },
      series: [
        {
          type: 'line',
          data: plotData,
          showSymbol: maxRank <= 20,
          symbolSize: 5,
          color,
          lineStyle: { width: 2 },
          markPoint: {
            symbol: 'pin',
            symbolSize: 40,
            data: [{ name: 'H', coord: [1, high], value: high }],
            label: { show: true, fontSize: 10 },
          },
          markLine: {
            symbol: 'none',
            data: markLines,
          },
        },
      ],
    } satisfies EChartsOption
  }, [color, highPoints, lowPoints, decay, rankLimit, t])

  return (
    <EchartsContainer
      option={option}
      opts={{ renderer: 'svg' }}
      style={{ width: '100%', height: '14rem', display: 'flex' }}
    />
  )
}
