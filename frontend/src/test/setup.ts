// React 19 requires this flag to enable act() diagnostics in non-RTL tests.
;(globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT: boolean }).IS_REACT_ACT_ENVIRONMENT = true
