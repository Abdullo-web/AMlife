import { useCallback, useEffect, useRef, useState } from 'react'

/*
  Загружает данные и следит за состоянием:
    const { data, loading, error, reload, setData } = useAsync(() => productsApi.get(id), [id])

  Если параметры поменялись до ответа сервера, старый ответ игнорируется.
*/
export function useAsync(load, deps = []) {
  const [state, setState] = useState({ data: null, loading: true, error: null })
  const requestId = useRef(0)

  const run = useCallback(() => {
    const id = ++requestId.current
    setState((previous) => ({ ...previous, loading: true, error: null }))

    return Promise.resolve()
      .then(load)
      .then((data) => {
        if (id === requestId.current) setState({ data, loading: false, error: null })
      })
      .catch((error) => {
        if (id === requestId.current) setState({ data: null, loading: false, error })
      })
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps)

  useEffect(() => {
    run()
  }, [run])

  const setData = useCallback((update) => {
    setState((previous) => ({
      ...previous,
      data: typeof update === 'function' ? update(previous.data) : update,
    }))
  }, [])

  return { ...state, reload: run, setData }
}
