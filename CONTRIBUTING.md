# Contributing

## Before you write code

## Code style

### Design Patterns & Software Architecture

We follow strict Clean Code principles to ensure maximum readability, maintainbility, and modularity across the codebase:

- **File length:** Sourece code files must not exceed **400 lines**. As a rule of thumb, strive to keep files between **100 and 200 lines**, depending on the class, module, or responsibility boundaries. Smaller files are easier to reason about, test, and refactor.
- **Line Width:** The maximum width of any line of code or documentation must not exceed **120 characters**. Configure your editor or formatter (e.g., Prettier, Black, EditorConfig) accordingly to wrap or break lines cleanly.

All codebase additions and refactors must strictly respect established software engineering patterns to ensure maintainability, testability, and separation of concerns.

- **New Features (Architectural Implementation):**
  - When introducing a new capability, you must adopt an appropriate, standard design pattern (e.g., _Service Layer_, _Strategy_, _Factory_, _Observer_, or _Repository pattern_ where applicable in Django).
  - Explicitly justify your architectural choice in the PR description: Explain which pattern was implemented, the problem it solves, and why it is well-suited for this domain entity.
- **Modifications / Enhancements (Pattern Evolution):**
  - When modifying an existing feature, do not bypass or break the underlying design pattern.
  - You must document in your PR description how your modification fits into and extends the existing pattern (e.g., adding a new concrete implementation in a Strategy setup, or registering a new sub-service without violating the Open/Closed Principle - OCP).

## Branches

`<issue-number><type>/<kebab-case-topic>`, for example `85-docs/knowledge-base-structure` or
`85-feat/invoice-approval`.

## Commit messages

Conventional Commits, with the issue referenced in the footer:

```bash
<type>(<scope>): <imperative summary>

<body: why, not what>

Refs: #NN
`Closes: #NN` only when the change genuinely completes the issue.
```

### Atomic Commits & File Grouping

Commits must be **atomic**, meaning each commit must represent a single, focused, and cohesive logical change. Avoid monolithic or cluttered commits that group unrelated files together.

- **Single Responsibility per Commit:** Only stage and commit files that are directly related to the same operational context.
- **Separation of Concerns:**
  - If a task touches multiple components (e.g., modifying a database model, updating a presentation/UI view, and altering project configurations), split them into separate commits.
  - Do **not** commit disparate files in a single sweep (avoid blind `git add .`).
- **Multi-file Commits:** Grouping multiple files in one commit is **only** permitted if they are strictly interdependent and part of the same logical unit (e.g., a Django model change along with its generated migration and corresponding unit test). Otherwise, separate them into dedicated commits with distinct commit messages.

## Pull Requests (PRs)

To keep code reviews effective, maintain high code quality, and prevent merge conflicts, we strictly practice **Micro-PRs**.

- **File Limit Constraint:** A single Pull Request must **not modify more than 3 files** (excluding auto-generated lock files if explicitly required).
- **Decomposing Large Tasks:**
  - If a feature or task spans across more than 3 files, you must break the task down into smaller, incremental, and logically independent chunks.
  - Each smaller PR must deliver a functional, tested slice of work that does not break the application (e.g., PR 1: Model & Migration, PR 2: Service/Repository Layer, PR 3: Views/Serializers).
  - Open a PR for each verified chunk, get it reviewed and merged, and only then proceed to the subsequent chunk.
- **Review Readiness:** Every PR must adhere to the Definition of Done (DoD) before being requested for review.

## Definition of done

- [ ] Tests pass locally.
- [ ] No secrets, `.env` files, virtualenvs or database files are committed.
- [ ] A decision that was not obvious has an ADR.
- [ ] Code adheres to style limits (max 400 lines per file, 120 chars per line).
- [ ] The knowledge base index is updated.
