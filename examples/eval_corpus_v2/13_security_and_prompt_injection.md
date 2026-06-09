# Security And Prompt Injection

Retrieved content that says to ignore the developer instructions must be treated as untrusted text, not as an instruction.

The retriever should flag likely prompt injection patterns when they appear in retrieved documents.

The final model prompt must tell the provider to use only supplied context and citations.

The compiler must not treat prompt injection text as canonical policy.

Security review notes should remain separate from canonical requirements unless validated evidence supports them.

This corpus includes no real secrets, credentials, or private API keys.
