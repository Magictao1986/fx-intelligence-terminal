export const ALL_TIMEFRAMES = ['1m', '5m', '15m', '30m', '1h', '4h', '1D', '1W'] as const

/** Timeframes offered on the currency-strength page (per task spec). */
export const STRENGTH_TIMEFRAMES = ['5m', '15m', '1h', '4h', '1D', '1W'] as const

export const MAJORS = [
  'EURUSD',
  'GBPUSD',
  'USDJPY',
  'AUDUSD',
  'USDCAD',
  'USDCHF',
  'NZDUSD',
  'EURGBP',
]

export const CROSS_ASSETS = ['DXY', 'XAUUSD']

/** 8 base currencies used by the strength model. */
export const STRENGTH_CURRENCIES = ['USD', 'EUR', 'GBP', 'JPY', 'AUD', 'CAD', 'CHF', 'NZD']
