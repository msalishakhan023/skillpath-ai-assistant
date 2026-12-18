def chat(messages, temperature=0.0, max_tokens=1024, retries=4, **kw):
    for attempt in range(retries):
        try:
            t0 = time.perf_counter()

            response = client.chat.completions.create(
                model=MODEL,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
                reasoning_effort="none",
                **kw
            )

            LOG.append({
                "in": response.usage.prompt_tokens,
                "out": response.usage.completion_tokens,
                "sec": round(time.perf_counter() - t0, 2),
            })

            content = response.choices[0].message.content
            if not content or not content.strip():
                raise ValueError(
                    f"Empty content from {MODEL}. "
                    f"finish_reason={response.choices[0].finish_reason}, "
                    f"usage={response.usage}"
                )

            return content

        except Exception as e:
            status = getattr(e, "status_code", None)

            if status in (429, 500, 502, 503) and attempt < retries - 1:
                wait = 2 ** attempt + random.random()
                time.sleep(wait)
            else:
                raise
