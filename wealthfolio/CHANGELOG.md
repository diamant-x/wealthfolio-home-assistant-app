# Changelog

## 1.1.1

- Update Wealthfolio to 3.14.1, including account grouping and ordering,
  institutions, redesigned goals and Dashboard cards, and Spending
  improvements.
- Keep the custom latest-quote refresh patch for custom providers, verified
  against 3.14.1.
- If returns are missing or calculated history is unusually large, run
  **Refresh full history** from the Dashboard's Investments view. This rebuilds
  derived data while preserving activities, manual prices and broker prices.
  Back up `/data` first.
- Review the upstream 3.14.1 release notes for manual data corrections,
  including UK dividends previously imported by the Dividends Importer add-on.

## 1.1.0

- Update Wealthfolio to 3.14.0 (payees and recurring payments, rebuilt
  Performance page, money-/time-weighted returns, risk panel, and Excel, OFX,
  QFX, Wealthsimple and Schwab imports).
- Keep the latest-quote refresh patch for custom providers, verified against
  3.14.0.
- Back up `/data` before updating: the first start migrates the database and
  recalculates history, and downgrading to 3.13.1 is not supported.

## 1.0.1

- Refresh today's latest quote for custom providers when historical data lags.
- Build the server from the matching upstream Wealthfolio source with the
  focused quote-refresh patch while retaining the official runtime image.

## 1.0.0

- Initial Home Assistant app release.
