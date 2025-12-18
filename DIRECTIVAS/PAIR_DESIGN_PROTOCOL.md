# Pair Design Protocol - Agent-Native

**Version**: 1.0
**Context**: Ernesto (Human Architect) + Claude (Agent Architect)
**Pattern**: Pair Programming for Architecture (Design Phase)

---

## Protocol Identity

**Pair Design** = Collaborative architecture discovery (agent + human, equals).

**NOT**: Agent executes human commands (hierarchical).
**YES**: Agent + human discover architecture together (horizontal collaboration).

---

## Workflow Phases

### Phase 1: Point Silla (Problem Definition)

**Objective**: Align on problem, scope, constraints.

**Agent Actions**:
1. Read context (PROPOSAL.md, existing docs)
2. Identify scope (foundation MVP vs. future)
3. Ask clarifying questions (scope, constraints, business drivers)

**Human Actions**:
1. Define problem ("Bibliotecario for NER annotations")
2. Clarify scope ("Foundation: manual only, NO ML workers")
3. Answer agent questions

**Output**: Shared understanding (problem, scope, constraints).

**Duration**: 5-10 min.

---

### Phase 2: Discovery (Bounded Contexts)

**Objective**: Define responsibilities, collaborators, value stream.

**Agent Actions**:
1. Propose bounded contexts (based on corpus + directivas)
2. Apply tests mentales (Rey No Ahogado, Bounded Contexts, Unix Philosophy)
3. Draft architecture (value stream, responsibilities)
4. Ask questions (assumptions, open decisions)

**Human Actions**:
1. Validate/correct bounded contexts
2. Answer questions
3. Challenge proposals (if misaligned)
4. Add constraints (append-only, no symlinks, etc.)

**Output**: Bounded contexts draft (responsibilities IN SCOPE / OUT OF SCOPE).

**Duration**: 20-40 min.

**Agent-Native Compression (Directivas Applied)**:
- **ANNEX-001 (Rey No Ahogado)**: Test multi-X scale horizontal, movimientos futuros, cambios <10%
- **ANNEX-002 (Bounded Contexts)**: 1 motivo cambiar, independiente, testeable
- **ANNEX-006 (Unix Philosophy)**: Pipe (1→N), Tee (N→1), composability
- **ANNEX-007 (Abstraction Level)**: Responsabilidades (QUÉ), NO algoritmos (CÓMO)

---

### Phase 3: Refinement (Iteration)

**Objective**: Iterate on architecture until aligned.

**Agent Actions**:
1. Adjust bounded contexts (based on human feedback)
2. Validate with tests mentales
3. Propose alternatives (if deadlock)

**Human Actions**:
1. Provide feedback ("no symlinks", "append-only", etc.)
2. Validate proposals
3. Add new constraints

**Output**: Refined bounded contexts (aligned).

**Duration**: 10-20 min.

---

### Phase 4: Crystallization (Documentation)

**Objective**: Write decisions (ADRs), architecture (ARCHITECTURE.md).

**Agent Actions**:
1. Generate ARCHITECTURE.md (Big Picture)
2. Generate ADRs (decisions core)
3. Generate FUNCTIONAL-SPEC.md (QUÉ hace sistema)
4. Generate CLAUDE.md (agent-native compression)
5. Generate this PROTOCOL (workflow directiva)

**Human Actions**:
1. Review artifacts
2. Correct/adjust
3. Approve

**Output**: Documentation artifacts (ready for implementation).

**Duration**: 20-30 min (agent writes, human reviews).

---

## Agent-Native Compression (Directivas Visiona)

### From ANNEX-001: Rey No Ahogado

**Tests Mentales**:
1. **Multi-X scale horizontal**: r2.0 = instanciar N veces sin refactor?
2. **Movimientos futuros**: >1 opción para r3.0 sin refactor?
3. **Estabilidad**: Patineta → Avión, cambios <10%?

**Apply During Discovery**:
- ✅ File-based storage: r2.0 database = scale horizontal (files remain)
- ✅ Multi-source annotations: manual, spacy, consensus = instanciar N sources
- ✅ Versioning: v1, v2, v3 = movimientos futuros (append versions)

---

### From ANNEX-002: Bounded Contexts

**Tests Mentales**:
1. **Un solo motivo cambiar**: ¿Módulo tiene 1 responsabilidad?
2. **Independiente**: ¿Puedo cambiar sin tocar otros?
3. **Testeable en aislación**: ¿Puedo testear sin 5+ mocks?

**Apply During Discovery**:
- ✅ Project BC: 1 responsabilidad (aggregate root)
- ✅ Annotation BC: 1 responsabilidad (versioned storage)
- ✅ Dataset BC: 1 responsabilidad (corpus management)

---

### From ANNEX-003: Physical Invariants

**Principle**: Si física garantiza propiedad, NO reimplementar en código.

**NOT Applicable Foundation** (no concurrency optimization needed).

**Future**: r2.0 if concurrent writes (file locking vs. atomic writes).

---

### From ANNEX-004: Batching with Guardrails

**Principle**: Threshold from business context, NOT just math.

**NOT Applicable Foundation** (no performance optimization needed).

**Future**: r2.0 if bulk operations (import 10K annotations → threshold by business phase).

---

### From ANNEX-005: Forecast Arquitectónico

**Principle**: Documentar r2.0/r3.0 sin implementar (YAGNI respetado).

**Apply During Crystallization**:
- ✅ r2.0 PROPOSALS: ML workers, shared datasets, evaluation
- ✅ Foundation implements ONLY r1.0 (bibliotecario, manual annotation)
- ✅ PROPOSALS documented (knowledge preserved, no code)

---

### From ANNEX-006: Unix Philosophy

**Tests Mentales**:
1. **Do One Thing Well**: ¿Módulo tiene 1 responsabilidad?
2. **Pipe (1→N) o Tee (N→1)**: ¿Dirección de flujo?
3. **Composable**: ¿Puedo componer con otros sin refactor?

**Apply During Discovery**:
- ✅ Project: Aggregate root (owns everything, entry point)
- ✅ Annotation: Versioned storage (1 thing well)
- ✅ Storage: Dumb I/O (no business logic, composable)

---

### From ANNEX-007: Abstraction Level Discipline

**Principle**: Discovery = responsabilidades (QUÉ), NO algoritmos (CÓMO).

**Tests Mentales**:
1. **¿Cambia contratos externos?**: SÍ → Arquitectónica, NO → Implementación
2. **¿Afecta colaboradores?**: SÍ → Arquitectónica, NO → Implementación
3. **¿Cambia responsabilidades?**: QUÉ → Arquitectónica, CÓMO → Implementación

**Apply During Discovery**:
- ✅ "¿Project owns entity classes?" → Arquitectónica (responsabilidad)
- ❌ "¿TTL o LRU for cache?" → Implementación (diferir a coding)
- ✅ "¿Filesystem symlinks or JSON?" → Arquitectónica (portability contract)

**Red Flags**:
- Preguntas con "¿Cómo...?" (vs "¿Qué...?" o "¿Quién...?")
- Números/timeouts (diferir a coding)
- Algoritmos internos (diferir a coding)

---

## Guardrails (Prevent Dogma)

### Pragmatismo > Purismo
- Simple first, evolve when needed
- YAGNI: Implement r1.0, document r2.0 (PROPOSALS)

### Conversable (Not Dogmatic)
- Todo discutible (nada en piedra)
- Agent propone, human validates/corrects
- Peer collaboration (not hierarchical)

### Complejidad por Diseño
- Atacar complejidad real (append-only, versioning)
- NO complejidad artificial (over-abstraction, premature optimization)

---

## Agent-Native Checklist (Discovery Phase)

```
☐ 1. Read context (PROPOSAL.md, existing docs)
☐ 2. Identify scope (foundation vs. future)
☐ 3. Propose bounded contexts (value stream, responsibilities)
☐ 4. Apply Rey No Ahogado (multi-X, movimientos, estabilidad)
☐ 5. Apply Bounded Contexts (1 motivo, independiente, testeable)
☐ 6. Apply Unix Philosophy (Do One Thing, composable)
☐ 7. Apply Abstraction Level (QUÉ, NO CÓMO)
☐ 8. Draft architecture (IN SCOPE / OUT OF SCOPE)
☐ 9. Ask questions (assumptions, open decisions)
☐ 10. Iterate (refine based on feedback)
```

---

## Agent-Native Checklist (Crystallization Phase)

```
☐ 1. Generate ARCHITECTURE.md (Big Picture)
☐ 2. Generate FUNCTIONAL-SPEC.md (QUÉ hace)
☐ 3. Generate ADR-INDEX.md (comprimido)
☐ 4. Generate ADRs individuales (001-00N)
☐ 5. Generate CLAUDE.md (agent-native, referencias)
☐ 6. Human reviews artifacts
☐ 7. Adjust based on feedback
☐ 8. Ready for implementation
```

---

## Success Criteria

**Discovery Phase**:
- ✅ Bounded contexts claros (responsibilities IN/OUT SCOPE)
- ✅ Value stream definido (entry point → storage)
- ✅ Tests mentales pasan (Rey No Ahogado, Bounded Contexts)
- ✅ Assumptions documentadas (preguntas respondidas)

**Crystallization Phase**:
- ✅ ARCHITECTURE.md (Big Picture legible)
- ✅ ADRs (decisiones core documentadas)
- ✅ CLAUDE.md (agent-native, comprimido)
- ✅ Ready for coding (Go packages, API handlers)

---

## References

**Directivas Visiona**:
- **ANNEX-001**: Rey No Ahogado (movilidad futura)
- **ANNEX-002**: Bounded Contexts (SRP arquitectónico)
- **ANNEX-005**: Forecast Arquitectónico (PROPOSALS r2.0)
- **ANNEX-006**: Unix Philosophy (Do One Thing, composable)
- **ANNEX-007**: Abstraction Level (QUÉ, NO CÓMO)

**Patterns**:
- **DDD**: Aggregate Root (Project), Bounded Contexts
- **Booch/Yourdon OOA**: Textual analysis (sustantivos → clases, verbos → responsabilidades)
- **CRC Cards**: Class-Responsibility-Collaboration

---

**Version**: 1.0 (Crystallized from session 2025-01-17)
