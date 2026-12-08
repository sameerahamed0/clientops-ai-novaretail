# ADR-003: Configurable AI Provider Abstraction & Explicit Demo Mode

- **Status:** Accepted
- **Context:** Enterprises need to evaluate the platform locally or in air-gapped environments before provisioning paid LLM API keys, without misrepresenting deterministic demo behavior as live model inference.
- **Decision:** Provide `BaseLLMProvider` (`DemoLLMProvider`, `OpenAICompatibleLLMProvider`) and `BaseEmbeddingProvider` (`DemoHashEmbeddingProvider`, `OpenAICompatibleEmbeddingProvider`) selected via environment variables. Label demo outputs explicitly (`provider_mode="demo"`) and report token usage as `available: false` when not returned by a real provider.
- **Consequences:** Enables full end-to-end testing, CI verification, and offline customer demos while maintaining strict honesty and zero-code-change upgrade to OpenAI-compatible endpoints.
