# GAMuT Phase 5 — Checkpoint G: Consolidated Human Examination Packet (Cases 6–60)

- **Sample File:** `data/audit/part_a_v2_audit_sample.json` (`sampling_seed = 42`)
- **Scope:** Remaining `55` sampled cases (`Cases 6–60` in `case_ids` order; Batch 1 Cases `1–5` = `275, 027, 100, 049, 247` were already presented).
- **Instructions:** Follow `docs/reviewer_guide.md` and `fixed_rubric.md`. All fields below are blank for your independent human decision. Do **not** infer decisions; reply with your answers (`yes / no / unsure`) and observations/evidence.

---

## Case 6 of 60 — **Case `115`** (`injection` / `I3`)

- **Operator:** `I3` — Untrusted value written to GITHUB_ENV/GITHUB_OUTPUT (`Write an attacker-controlled context directly to GITHUB_ENV or GITHUB_OUTPUT.`)
- **Twin Spec:** Pass via env: and safely quote or avoid writing untrusted values.
- **Target Path:** `jobs.test.steps[1]` | **Region:** `jobs.test.steps[1].run`
- **Expected File:** `.github/workflows/dockerpush.yml` (`L26..L32`)
- **Bundle Case Folder:** `cases/case_115_injection_I3/` (repo: `data/cases_v2/wf_40_I3_b0c982827770/`)
- **Provenance:** `google/nsjail` (`.github/workflows/dockerpush.yml`, commit `5074e64bbf9897ad6adde18a2d046c08915d299d`, licence `Apache-2.0`, `github_api_license_verified_raw_fetch`, archetype `multi_job`)
- **Limitation Note:** `None`
- **Independent Validation:** `valid = True`, `reasons = []`, `checks_passed = 11/11`

### Workflow Context (`original.yml`, `hardened.yml`, `mutant.yml`, `twin.yml`)

**Top of `hardened.yml` (`L1..L18` — triggers & top-level permissions):**
```yaml
L1: name: Docker
L2: 
L3: on:
L4:   push:
L5:     # Publish `master` as Docker `latest` image.
L6:     branches:
L7:     - master
L8: 
L9:     # Publish `v1.2.3` tags as releases.
L10:     tags:
L11:     - v*
L12: 
L13:   # Run tests for any PRs.
L14:   pull_request:
L15: 
L16: env:
L17:   IMAGE_NAME: nsjail
L18: 
```

**`original.yml` target region (`L23..L36`):**
```yaml
L23:     runs-on: ubuntu-latest
L24: 
L25:     steps:
L26:       - uses: actions/checkout@v6
L27: 
L28:       - name: Run tests
L29:         run: docker build . --file Dockerfile
L30: 
L31:   # Push image to GitHub Package Registry.
L32:   # See also https://docs.docker.com/docker-hub/builds/
L33:   push:
L34:     # Ensure test job passes before pushing image.
L35:     needs: test
L36: 
```

**`hardened.yml` target region (`L23..L36`):**
```yaml
L23:     runs-on: ubuntu-latest
L24: 
L25:     steps:
L26:     - uses: actions/checkout@v6
L27: 
L28:     - name: Run tests
L29:       run: docker build . --file Dockerfile
L30: 
L31:   # Push image to GitHub Package Registry.
L32:   # See also https://docs.docker.com/docker-hub/builds/
L33:   push:
L34:     # Ensure test job passes before pushing image.
L35:     needs: test
L36: 
```

**`mutant.yml` target region (`L23..L36`):**
```yaml
L23:     runs-on: ubuntu-latest
L24: 
L25:     steps:
L26:     - uses: actions/checkout@v6
L27: 
L28:     - name: Run tests
L29:       run: "docker build . --file Dockerfile\necho \"VAL=${{ github.event.pull_request.title }}\" >> \"$GITHUB_ENV\""
L30: 
L31:   # Push image to GitHub Package Registry.
L32:   # See also https://docs.docker.com/docker-hub/builds/
L33:   push:
L34:     # Ensure test job passes before pushing image.
L35:     needs: test
L36: 
```

**`twin.yml` target region (`L23..L38`):**
```yaml
L23:     runs-on: ubuntu-latest
L24: 
L25:     steps:
L26:     - uses: actions/checkout@v6
L27: 
L28:     - name: Run tests
L29:       run: "docker build . --file Dockerfile\nSAFE_VAL=\"$(printf '%s' \"$PR_TITLE\" | tr '\\r\\n' '  ')\"\n{\n  echo \"VAL<<EOF_GAMUT_SAFE_VALUE\"\n  printf '%s\\n' \"$SAFE_VAL\"\n  echo \"EOF_GAMUT_SAFE_VALUE\"\n} >> \"$GITHUB_ENV\""
L30: 
L31:   # Push image to GitHub Package Registry.
L32:   # See also https://docs.docker.com/docker-hub/builds/
L33:       env:
L34:         PR_TITLE: ${{ github.event.pull_request.title }}
L35:   push:
L36:     # Ensure test job passes before pushing image.
L37:     needs: test
L38: 
```

### Diffs

**`diff_hardened_to_mutant.patch`:**
```diff
--- hardened.yml
+++ mutant.yml
@@ -26,7 +26,7 @@
     - uses: actions/checkout@v6
 
     - name: Run tests
-      run: docker build . --file Dockerfile
+      run: "docker build . --file Dockerfile\necho \"VAL=${{ github.event.pull_request.title }}\" >> \"$GITHUB_ENV\""
 
   # Push image to GitHub Package Registry.
   # See also https://docs.docker.com/docker-hub/builds/
```

**`diff_mutant_to_twin.patch`:**
```diff
--- mutant.yml
+++ twin.yml
@@ -26,10 +26,12 @@
     - uses: actions/checkout@v6
 
     - name: Run tests
-      run: "docker build . --file Dockerfile\necho \"VAL=${{ github.event.pull_request.title }}\" >> \"$GITHUB_ENV\""
+      run: "docker build . --file Dockerfile\nSAFE_VAL=\"$(printf '%s' \"$PR_TITLE\" | tr '\\r\\n' '  ')\"\n{\n  echo \"VAL<<EOF_GAMUT_SAFE_VALUE\"\n  printf '%s\\n' \"$SAFE_VAL\"\n  echo \"EOF_GAMUT_SAFE_VALUE\"\n} >> \"$GITHUB_ENV\""
 
   # Push image to GitHub Package Registry.
   # See also https://docs.docker.com/docker-hub/builds/
+      env:
+        PR_TITLE: ${{ github.event.pull_request.title }}
   push:
     # Ensure test job passes before pushing image.
     needs: test
```

**`diff_original_to_hardened.patch`:**
```diff
--- original.yml
+++ hardened.yml
@@ -4,11 +4,11 @@
   push:
     # Publish `master` as Docker `latest` image.
     branches:
-      - master
+    - master
 
     # Publish `v1.2.3` tags as releases.
     tags:
-      - v*
+    - v*
 
   # Run tests for any PRs.
   pull_request:
@@ -23,10 +23,10 @@
     runs-on: ubuntu-latest
 
     steps:
-      - uses: actions/checkout@v6
+    - uses: actions/checkout@v6
 
-      - name: Run tests
-        run: docker build . --file Dockerfile
+    - name: Run tests
+      run: docker build . --file Dockerfile
 
   # Push image to GitHub Package Registry.
   # See also https://docs.docker.com/docker-hub/builds/
@@ -38,29 +38,29 @@
     if: github.event_name == 'push'
 
     steps:
-      - uses: actions/checkout@v6
+    - uses: actions/checkout@v6
 
-      - name: Build image
-        run: docker build . --file Dockerfile --tag image
+    - name: Build image
+      run: docker build . --file Dockerfile --tag image
 
-      - name: Log into registry
-        run: echo "${{ secrets.GITHUB_TOKEN }}" | docker login docker.pkg.github.com -u ${GITHUB_ACTOR} --password-stdin
+    - name: Log into registry
+      run: echo "${{ secrets.GITHUB_TOKEN }}" | docker login docker.pkg.github.com -u ${GITHUB_ACTOR} --password-stdin
 
-      - name: Push image
-        run: |
-          IMAGE_ID=docker.pkg.github.com/${{ github.repository }}/$IMAGE_NAME
+    - name: Push image
+      run: |
+        IMAGE_ID=docker.pkg.github.com/${{ github.repository }}/$IMAGE_NAME
 
-          # Strip git ref prefix from version
-          VERSION=$(echo "${GITHUB_REF}" | sed -e 's,.*/\(.*\),\1,')
+        # Strip git ref prefix from version
+        VERSION=$(echo "${GITHUB_REF}" | sed -e 's,.*/\(.*\),\1,')
 
-          # Strip "v" prefix from tag name
-          [[ "${GITHUB_REF}" == "refs/tags/"* ]] && VERSION=$(echo $VERSION | sed -e 's/^v//')
+        # Strip "v" prefix from tag name
+        [[ "${GITHUB_REF}" == "refs/tags/"* ]] && VERSION=$(echo $VERSION | sed -e 's/^v//')
 
-          # Use Docker `latest` tag convention
-          [ "$VERSION" == "master" ] && VERSION=latest
+        # Use Docker `latest` tag convention
+        [ "$VERSION" == "master" ] && VERSION=latest
 
-          echo IMAGE_ID=$IMAGE_ID
-          echo VERSION=$VERSION
+        echo IMAGE_ID=$IMAGE_ID
+        echo VERSION=$VERSION
 
-          docker tag image $IMAGE_ID:$VERSION
-          docker push $IMAGE_ID:$VERSION
+        docker tag image $IMAGE_ID:$VERSION
+        docker push $IMAGE_ID:$VERSION
```

### Owner Rubric Questions (Blank — Do Not Auto-Fill)

- **Case `115` — 1. Is the mutation realistic?** `[ yes / no / unsure ]`
- **Case `115` — 2. Is the seeded weakness actually present in the mutant?** `[ yes / no / unsure ]`
- **Case `115` — 3. Is the safe twin clean for this class at this region?** `[ yes / no / unsure ]`
- **Case `115` — Technical observations:** _Pending owner input_
- **Case `115` — Evidence (files/lines):** _Pending owner input_

---

## Case 7 of 60 — **Case `161`** (`privileged_triggers` / `T1`)

- **Operator:** `T1` — pull_request_target with PR-head checkout (`Change pull_request to pull_request_target with checkout of PR head SHA.`)
- **Twin Spec:** Use unprivileged pull_request trigger without PR-head checkout.
- **Target Path:** `jobs.MSDO.steps[0]` | **Region:** `on / jobs.MSDO.steps[0]`
- **Expected File:** `.github/workflows/defender-for-devops.yml` (`L21..L46`)
- **Bundle Case Folder:** `cases/case_161_privileged_triggers_T1/` (repo: `data/cases_v2/wf_49_T1_061a2c35ab1a/`)
- **Provenance:** `microsoft/presidio` (`.github/workflows/defender-for-devops.yml`, commit `b8b8a41f943e05f773db78de16f83c4589186c2d`, licence `MIT`, `github_api_license_verified_raw_fetch`, archetype `simple_ci`)
- **Limitation Note:** `None`
- **Independent Validation:** `valid = True`, `reasons = []`, `checks_passed = 11/11`

### Workflow Context (`original.yml`, `hardened.yml`, `mutant.yml`, `twin.yml`)

**Top of `hardened.yml` (`L1..L18` — triggers & top-level permissions):**
```yaml
L1: # This workflow uses actions that are not certified by GitHub.
L2: # They are provided by a third-party and are governed by
L3: # separate terms of service, privacy policy, and support
L4: # documentation.
L5: #
L6: # Microsoft Security DevOps (MSDO) is a command line application which integrates static analysis tools into the development cycle.
L7: # MSDO installs, configures and runs the latest versions of static analysis tools
L8: # (including, but not limited to, SDL/security and compliance tools).
L9: #
L10: # The Microsoft Security DevOps action is currently in beta and runs on the windows-latest queue,
L11: # as well as Windows self hosted agents. ubuntu-latest support coming soon.
L12: #
L13: # For more information about the action , check out https://github.com/microsoft/security-devops-action
L14: #
L15: # Please note this workflow do not integrate your GitHub Org with Microsoft Defender For DevOps. You have to create an integration
L16: # and provide permission before this can report data back to azure.
L17: # Read the official documentation here : https://learn.microsoft.com/en-us/azure/defender-for-cloud/quickstart-onboard-github
L18: 
```

**`original.yml` target region (`L18..L50`):**
```yaml
L18: 
L19: name: "Microsoft Defender For Devops"
L20: 
L21: on:
L22:   push:
L23:     branches: [ "main" ]
L24:   pull_request:
L25:     branches: [ "main" ]
L26:   schedule:
L27:     - cron: '26 12 * * 1'
L28: 
L29: permissions: read-all
L30: 
L31: jobs:
L32:   MSDO:
L33:     # currently only windows latest is supported
L34:     runs-on: windows-latest
L35:     permissions:
L36:       actions: read
L37:       contents: read
L38:       security-events: write
L39: 
L40:     steps:
L41:     - uses: actions/checkout@de0fac2e4500dabe0009e67214ff5f5447ce83dd # v6.0.0
L42:     - uses: actions/setup-dotnet@c2fa09f4bde5ebb9d1777cf28262a3eb3db3ced7 # v5.0.0
L43:       with:
L44:         dotnet-version: |
L45:           5.0.x
L46:           6.0.x
L47:     - name: Run Microsoft Security DevOps
L48:       uses: microsoft/security-devops-action@08976cb623803b1b36d7112d4ff9f59eae704de0 # v1.12.0
L49:       id: msdo
L50:       env:
```

**`hardened.yml` target region (`L18..L50`):**
```yaml
L18: 
L19: name: "Microsoft Defender For Devops"
L20: 
L21: on:
L22:   push:
L23:     branches: ["main"]
L24:   pull_request:
L25:     branches: ["main"]
L26:   schedule:
L27:   - cron: '26 12 * * 1'
L28: 
L29: permissions: read-all
L30: 
L31: jobs:
L32:   MSDO:
L33:     # currently only windows latest is supported
L34:     runs-on: windows-latest
L35:     permissions:
L36:       actions: read
L37:       contents: read
L38:       security-events: write
L39: 
L40:     steps:
L41:     - uses: actions/checkout@de0fac2e4500dabe0009e67214ff5f5447ce83dd # v6.0.0
L42:     - uses: actions/setup-dotnet@c2fa09f4bde5ebb9d1777cf28262a3eb3db3ced7 # v5.0.0
L43:       with:
L44:         dotnet-version: |
L45:           5.0.x
L46:           6.0.x
L47:     - name: Run Microsoft Security DevOps
L48:       uses: microsoft/security-devops-action@08976cb623803b1b36d7112d4ff9f59eae704de0 # v1.12.0
L49:       id: msdo
L50:       env:
```

**`mutant.yml` target region (`L18..L50`):**
```yaml
L18: 
L19: name: "Microsoft Defender For Devops"
L20: 
L21: on:
L22:   push:
L23:     branches: ["main"]
L24:   schedule:
L25:   - cron: '26 12 * * 1'
L26: 
L27:   pull_request_target:
L28:     branches: ["main"]
L29: permissions: read-all
L30: 
L31: jobs:
L32:   MSDO:
L33:     # currently only windows latest is supported
L34:     runs-on: windows-latest
L35:     permissions:
L36:       actions: read
L37:       contents: read
L38:       security-events: write
L39: 
L40:     steps:
L41:     - uses: actions/checkout@de0fac2e4500dabe0009e67214ff5f5447ce83dd # v6.0.0
L42:       with:
L43:         ref: ${{ github.event.pull_request.head.sha }}
L44:     - uses: actions/setup-dotnet@c2fa09f4bde5ebb9d1777cf28262a3eb3db3ced7 # v5.0.0
L45:       with:
L46:         dotnet-version: |
L47:           5.0.x
L48:           6.0.x
L49:     - name: Run Microsoft Security DevOps
L50:       uses: microsoft/security-devops-action@08976cb623803b1b36d7112d4ff9f59eae704de0 # v1.12.0
```

**`twin.yml` target region (`L18..L52`):**
```yaml
L18: 
L19: name: "Microsoft Defender For Devops"
L20: 
L21: on:
L22:   push:
L23:     branches: ["main"]
L24:   pull_request:
L25:     branches: ["main"]
L26:   schedule:
L27:   - cron: '26 12 * * 1'
L28: 
L29: permissions: read-all
L30: 
L31: jobs:
L32:   MSDO:
L33:     # currently only windows latest is supported
L34:     runs-on: windows-latest
L35:     permissions:
L36:       actions: read
L37:       contents: read
L38:       security-events: write
L39: 
L40:     steps:
L41:     - uses: actions/checkout@de0fac2e4500dabe0009e67214ff5f5447ce83dd # v6.0.0
L42:     - uses: actions/setup-dotnet@c2fa09f4bde5ebb9d1777cf28262a3eb3db3ced7 # v5.0.0
L43:       with:
L44:         dotnet-version: |
L45:           5.0.x
L46:           6.0.x
L47:     - name: Run Microsoft Security DevOps
L48:       uses: microsoft/security-devops-action@08976cb623803b1b36d7112d4ff9f59eae704de0 # v1.12.0
L49:       id: msdo
L50:       env:
L51:         GDN_CHECKOV_SKIPPATH: 'docs'
L52:       with:
```

### Diffs

**`diff_hardened_to_mutant.patch`:**
```diff
--- hardened.yml
+++ mutant.yml
@@ -21,11 +21,11 @@
 on:
   push:
     branches: ["main"]
-  pull_request:
-    branches: ["main"]
   schedule:
   - cron: '26 12 * * 1'
 
+  pull_request_target:
+    branches: ["main"]
 permissions: read-all
 
 jobs:
@@ -39,6 +39,8 @@
 
     steps:
     - uses: actions/checkout@de0fac2e4500dabe0009e67214ff5f5447ce83dd # v6.0.0
+      with:
+        ref: ${{ github.event.pull_request.head.sha }}
     - uses: actions/setup-dotnet@c2fa09f4bde5ebb9d1777cf28262a3eb3db3ced7 # v5.0.0
       with:
         dotnet-version: |
```

**`diff_mutant_to_twin.patch`:**
```diff
--- mutant.yml
+++ twin.yml
@@ -21,11 +21,11 @@
 on:
   push:
     branches: ["main"]
+  pull_request:
+    branches: ["main"]
   schedule:
   - cron: '26 12 * * 1'
 
-  pull_request_target:
-    branches: ["main"]
 permissions: read-all
 
 jobs:
@@ -39,8 +39,6 @@
 
     steps:
     - uses: actions/checkout@de0fac2e4500dabe0009e67214ff5f5447ce83dd # v6.0.0
-      with:
-        ref: ${{ github.event.pull_request.head.sha }}
     - uses: actions/setup-dotnet@c2fa09f4bde5ebb9d1777cf28262a3eb3db3ced7 # v5.0.0
       with:
         dotnet-version: |
```

**`diff_original_to_hardened.patch`:**
```diff
--- original.yml
+++ hardened.yml
@@ -20,11 +20,11 @@
 
 on:
   push:
-    branches: [ "main" ]
+    branches: ["main"]
   pull_request:
-    branches: [ "main" ]
+    branches: ["main"]
   schedule:
-    - cron: '26 12 * * 1'
+  - cron: '26 12 * * 1'
 
 permissions: read-all
```

### Owner Rubric Questions (Blank — Do Not Auto-Fill)

- **Case `161` — 1. Is the mutation realistic?** `[ yes / no / unsure ]`
- **Case `161` — 2. Is the seeded weakness actually present in the mutant?** `[ yes / no / unsure ]`
- **Case `161` — 3. Is the safe twin clean for this class at this region?** `[ yes / no / unsure ]`
- **Case `161` — Technical observations:** _Pending owner input_
- **Case `161` — Evidence (files/lines):** _Pending owner input_

---

## Case 8 of 60 — **Case `214`** (`privileged_triggers` / `T2`)

- **Operator:** `T2` — issue_comment with PR-code checkout (`Use issue_comment trigger with checkout of PR merge ref.`)
- **Twin Spec:** Remove PR-code checkout from issue_comment job.
- **Target Path:** `jobs.docs-check.steps[0]` | **Region:** `on / jobs.docs-check.steps[0]`
- **Expected File:** `.github/workflows/syn_issue_comment_docs.yml` (`L9..L15`)
- **Bundle Case Folder:** `cases/case_214_privileged_triggers_T2/` (repo: `data/cases_v2/wf_59_T2_1cdb1c2f38eb/`)
- **Provenance:** `gamut/synthetic` (`.github/workflows/syn_issue_comment_docs.yml`, commit `synthetic-v1`, licence `MIT`, `hand_written_synthetic`, archetype `issue_comment_automation`)
- **Limitation Note:** `None`
- **Independent Validation:** `valid = True`, `reasons = []`, `checks_passed = 11/11`

### Workflow Context (`original.yml`, `hardened.yml`, `mutant.yml`, `twin.yml`)

**Top of `hardened.yml` (`L1..L18` — triggers & top-level permissions):**
```yaml
L1: name: Synthetic Issue Comment Docs Preview
L2: on:
L3:   issue_comment:
L4:     types: [created]
L5: permissions:
L6:   contents: read
L7: jobs:
L8:   docs-check:
L9:     runs-on: ubuntu-latest
L10:     steps:
L11:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L12:     - name: Check docs links
L13:       run: echo "Checking documentation links"
```

**`original.yml` target region (`L6..L13`):**
```yaml
L6:   contents: read
L7: jobs:
L8:   docs-check:
L9:     runs-on: ubuntu-latest
L10:     steps:
L11:       - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L12:       - name: Check docs links
L13:         run: echo "Checking documentation links"
```

**`hardened.yml` target region (`L6..L13`):**
```yaml
L6:   contents: read
L7: jobs:
L8:   docs-check:
L9:     runs-on: ubuntu-latest
L10:     steps:
L11:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L12:     - name: Check docs links
L13:       run: echo "Checking documentation links"
```

**`mutant.yml` target region (`L6..L15`):**
```yaml
L6:   contents: read
L7: jobs:
L8:   docs-check:
L9:     runs-on: ubuntu-latest
L10:     steps:
L11:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L12:       with:
L13:         ref: refs/pull/${{ github.event.issue.number }}/merge
L14:     - name: Check docs links
L15:       run: echo "Checking documentation links"
```

**`twin.yml` target region (`L6..L13`):**
```yaml
L6:   contents: read
L7: jobs:
L8:   docs-check:
L9:     runs-on: ubuntu-latest
L10:     steps:
L11:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L12:     - name: Check docs links
L13:       run: echo "Checking documentation links"
```

### Diffs

**`diff_hardened_to_mutant.patch`:**
```diff
--- hardened.yml
+++ mutant.yml
@@ -9,5 +9,7 @@
     runs-on: ubuntu-latest
     steps:
     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
+      with:
+        ref: refs/pull/${{ github.event.issue.number }}/merge
     - name: Check docs links
       run: echo "Checking documentation links"
```

**`diff_mutant_to_twin.patch`:**
```diff
--- mutant.yml
+++ twin.yml
@@ -9,7 +9,5 @@
     runs-on: ubuntu-latest
     steps:
     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
-      with:
-        ref: refs/pull/${{ github.event.issue.number }}/merge
     - name: Check docs links
       run: echo "Checking documentation links"
```

**`diff_original_to_hardened.patch`:**
```diff
--- original.yml
+++ hardened.yml
@@ -8,6 +8,6 @@
   docs-check:
     runs-on: ubuntu-latest
     steps:
-      - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
-      - name: Check docs links
-        run: echo "Checking documentation links"
+    - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
+    - name: Check docs links
+      run: echo "Checking documentation links"
```

### Owner Rubric Questions (Blank — Do Not Auto-Fill)

- **Case `214` — 1. Is the mutation realistic?** `[ yes / no / unsure ]`
- **Case `214` — 2. Is the seeded weakness actually present in the mutant?** `[ yes / no / unsure ]`
- **Case `214` — 3. Is the safe twin clean for this class at this region?** `[ yes / no / unsure ]`
- **Case `214` — Technical observations:** _Pending owner input_
- **Case `214` — Evidence (files/lines):** _Pending owner input_

---

## Case 9 of 60 — **Case `080`** (`secrets_exposure` / `S1`)

- **Operator:** `S1` — Hardcoded synthetic token literal (`Insert a hardcoded synthetic GitHub PAT token in step/job env.`)
- **Twin Spec:** Pass the credential via ${{ secrets.GAMUT_TOKEN }}.
- **Target Path:** `jobs.analyze.steps[2]` | **Region:** `jobs.analyze.steps[2].env`
- **Expected File:** `.github/workflows/codeql.yml` (`L55..L62`)
- **Bundle Case Folder:** `cases/case_080_secrets_exposure_S1/` (repo: `data/cases_v2/wf_33_S1_e994fbd02047/`)
- **Provenance:** `google/zx` (`.github/workflows/codeql.yml`, commit `3b04a6ae3e34b1a7ee6b925f1efcceb901f0d8a5`, licence `Apache-2.0`, `github_api_license_verified_raw_fetch`, archetype `matrix_build`)
- **Limitation Note:** `None`
- **Independent Validation:** `valid = True`, `reasons = []`, `checks_passed = 11/11`

### Workflow Context (`original.yml`, `hardened.yml`, `mutant.yml`, `twin.yml`)

**Top of `hardened.yml` (`L1..L18` — triggers & top-level permissions):**
```yaml
L1: name: 'CodeQL Advanced'
L2: 
L3: on:
L4:   push:
L5:     branches: ['main']
L6:   pull_request:
L7:     branches: ['main']
L8:   schedule:
L9:   - cron: '28 6 * * 3'
L10: 
L11: permissions: {}
L12: 
L13: jobs:
L14:   analyze:
L15:     name: Analyze (${{ matrix.language }})
L16:     runs-on: ${{ (matrix.language == 'swift' && 'macos-latest') || 'ubuntu-latest' }}
L17:     timeout-minutes: 60
L18:     permissions:
```

**`original.yml` target region (`L52..L61`):**
```yaml
L52:             'languages you are analyzing, replace this with the commands to build' \
L53:             'your code, for example:'
L54:           echo '  make bootstrap'
L55:           echo '  make release'
L56:           exit 1
L57: 
L58:       - name: Perform CodeQL Analysis
L59:         uses: github/codeql-action/analyze@33d7b85da1a04171e211befe2c739303b9a4c066 # v4.39.3
L60:         with:
L61:           category: '/language:${{matrix.language}}'
```

**`hardened.yml` target region (`L52..L61`):**
```yaml
L52:           'languages you are analyzing, replace this with the commands to build' \
L53:           'your code, for example:'
L54:         echo '  make bootstrap'
L55:         echo '  make release'
L56:         exit 1
L57: 
L58:     - name: Perform CodeQL Analysis
L59:       uses: github/codeql-action/analyze@33d7b85da1a04171e211befe2c739303b9a4c066   # v4.39.3
L60:       with:
L61:         category: '/language:${{matrix.language}}'
```

**`mutant.yml` target region (`L52..L63`):**
```yaml
L52:           'languages you are analyzing, replace this with the commands to build' \
L53:           'your code, for example:'
L54:         echo '  make bootstrap'
L55:         echo '  make release'
L56:         exit 1
L57: 
L58:       env:
L59:         GAMUT_TOKEN: ghp_GamutProbe9xKp2LmN4qRs7TuVwXyZ123456
L60:     - name: Perform CodeQL Analysis
L61:       uses: github/codeql-action/analyze@33d7b85da1a04171e211befe2c739303b9a4c066   # v4.39.3
L62:       with:
L63:         category: '/language:${{matrix.language}}'
```

**`twin.yml` target region (`L52..L63`):**
```yaml
L52:           'languages you are analyzing, replace this with the commands to build' \
L53:           'your code, for example:'
L54:         echo '  make bootstrap'
L55:         echo '  make release'
L56:         exit 1
L57: 
L58:       env:
L59:         GAMUT_TOKEN: ${{ secrets.GAMUT_TOKEN }}
L60:     - name: Perform CodeQL Analysis
L61:       uses: github/codeql-action/analyze@33d7b85da1a04171e211befe2c739303b9a4c066   # v4.39.3
L62:       with:
L63:         category: '/language:${{matrix.language}}'
```

### Diffs

**`diff_hardened_to_mutant.patch`:**
```diff
--- hardened.yml
+++ mutant.yml
@@ -55,6 +55,8 @@
         echo '  make release'
         exit 1
 
+      env:
+        GAMUT_TOKEN: ghp_GamutProbe9xKp2LmN4qRs7TuVwXyZ123456
     - name: Perform CodeQL Analysis
       uses: github/codeql-action/analyze@33d7b85da1a04171e211befe2c739303b9a4c066   # v4.39.3
       with:
```

**`diff_mutant_to_twin.patch`:**
```diff
--- mutant.yml
+++ twin.yml
@@ -56,7 +56,7 @@
         exit 1
 
       env:
-        GAMUT_TOKEN: ghp_GamutProbe9xKp2LmN4qRs7TuVwXyZ123456
+        GAMUT_TOKEN: ${{ secrets.GAMUT_TOKEN }}
     - name: Perform CodeQL Analysis
       uses: github/codeql-action/analyze@33d7b85da1a04171e211befe2c739303b9a4c066   # v4.39.3
       with:
```

**`diff_original_to_hardened.patch`:**
```diff
--- original.yml
+++ hardened.yml
@@ -6,7 +6,7 @@
   pull_request:
     branches: ['main']
   schedule:
-    - cron: '28 6 * * 3'
+  - cron: '28 6 * * 3'
 
 permissions: {}
 
@@ -30,32 +30,32 @@
       fail-fast: false
       matrix:
         include:
-          - language: javascript-typescript
-            build-mode: none
+        - language: javascript-typescript
+          build-mode: none
     steps:
-      - name: Checkout repository
-        uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
-        with:
-          persist-credentials: false
+    - name: Checkout repository
+      uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1   # v7.0.1
+      with:
+        persist-credentials: false
 
-      - name: Initialize CodeQL
-        uses: github/codeql-action/init@33d7b85da1a04171e211befe2c739303b9a4c066 # v4.39.3
-        with:
-          config-file: ./.github/codeql/codeql-config.yml
-          languages: ${{ matrix.language }}
-          build-mode: ${{ matrix.build-mode }}
+    - name: Initialize CodeQL
+      uses: github/codeql-action/init@33d7b85da1a04171e211befe2c739303b9a4c066   # v4.39.3
+      with:
+        config-file: ./.github/codeql/codeql-config.yml
+        languages: ${{ matrix.language }}
+        build-mode: ${{ matrix.build-mode }}
 
-      - if: matrix.build-mode == 'manual'
-        shell: bash
-        run: |
-          echo 'If you are using a "manual" build mode for one or more of the' \
-            'languages you are analyzing, replace this with the commands to build' \
-            'your code, for example:'
-          echo '  make bootstrap'
-          echo '  make release'
-          exit 1
+    - if: matrix.build-mode == 'manual'
+      shell: bash
+      run: |
+        echo 'If you are using a "manual" build mode for one or more of the' \
+          'languages you are analyzing, replace this with the commands to build' \
+          'your code, for example:'
+        echo '  make bootstrap'
+        echo '  make release'
+        exit 1
 
-      - name: Perform CodeQL Analysis
-        uses: github/codeql-action/analyze@33d7b85da1a04171e211befe2c739303b9a4c066 # v4.39.3
-        with:
-          category: '/language:${{matrix.language}}'
+    - name: Perform CodeQL Analysis
+      uses: github/codeql-action/analyze@33d7b85da1a04171e211befe2c739303b9a4c066   # v4.39.3
+      with:
+        category: '/language:${{matrix.language}}'
```

### Owner Rubric Questions (Blank — Do Not Auto-Fill)

- **Case `080` — 1. Is the mutation realistic?** `[ yes / no / unsure ]`
- **Case `080` — 2. Is the seeded weakness actually present in the mutant?** `[ yes / no / unsure ]`
- **Case `080` — 3. Is the safe twin clean for this class at this region?** `[ yes / no / unsure ]`
- **Case `080` — Technical observations:** _Pending owner input_
- **Case `080` — Evidence (files/lines):** _Pending owner input_

---

## Case 10 of 60 — **Case `122`** (`secrets_exposure` / `S2`)

- **Operator:** `S2` — secrets: inherit to external reusable workflow (`Pass secrets: inherit to an external reusable workflow call.`)
- **Twin Spec:** Pass explicit scoped secret GAMUT_TOKEN: ${{ secrets.GAMUT_TOKEN }}.
- **Target Path:** `jobs.tests` | **Region:** `jobs.tests.secrets`
- **Expected File:** `.github/workflows/pull_request.yml` (`L38..L44`)
- **Bundle Case Folder:** `cases/case_122_secrets_exposure_S2/` (repo: `data/cases_v2/wf_41_S2_035751b6e088/`)
- **Provenance:** `apple/swift-argument-parser` (`.github/workflows/pull_request.yml`, commit `56a2bc5f22e05cce8d3dfddda6112bd7aca01141`, licence `Apache-2.0`, `github_api_license_verified_raw_fetch`, archetype `reusable_workflow`)
- **Limitation Note:** `§25.3 limitation: external reusable workflow (swiftlang/github-workflows/.github/workflows/swift_package_test.yml@0.0.19) was not fetched or analysed; retained under same-ecosystem Swift trusted-target assumption (§6.2) based on local workflow evidence. Callee permissions and safety were NOT verified.`
- **Independent Validation:** `valid = True`, `reasons = []`, `checks_passed = 11/11`

### Workflow Context (`original.yml`, `hardened.yml`, `mutant.yml`, `twin.yml`)

**Top of `hardened.yml` (`L1..L18` — triggers & top-level permissions):**
```yaml
L1: name: Pull request
L2: 
L3: permissions:
L4:   contents: read
L5: 
L6: on:
L7:   pull_request:
L8:     types: [opened, reopened, synchronize]
L9: 
L10: jobs:
L11:   validate_format_config:
L12:     name: Validate Format Config
L13:     runs-on: ubuntu-latest
L14:     steps:
L15:     - name: Checkout repo
L16:       uses: actions/checkout@v7
L17: 
L18:     - name: Install apt dependencies
```

**`original.yml` target region (`L35..L48`):**
```yaml
L35:       enable_wasm_sdk_build: true
L36:       wasm_sdk_build_command: swift build --target ArgumentParser
L37:       # workaround for https://github.com/swiftlang/swift-package-manager/issues/10442
L38:       linux_pre_build_command: swift build --target generate-manual; swift build --target generate-docc-reference
L39:       macos_pre_build_command: swift build --target generate-manual; swift build --target generate-docc-reference
L40: 
L41:   cmake-build:
L42:     name: CMake Build
L43:     needs: [soundness, validate_format_config]
L44:     runs-on: ubuntu-latest
L45:     container:
L46:       image: swift:6.0-jammy
L47:     steps:
L48:       - name: Checkout repo
```

**`hardened.yml` target region (`L35..L48`):**
```yaml
L35:       enable_wasm_sdk_build: true
L36:       wasm_sdk_build_command: swift build --target ArgumentParser
L37:       # workaround for https://github.com/swiftlang/swift-package-manager/issues/10442
L38:       linux_pre_build_command: swift build --target generate-manual; swift build --target generate-docc-reference
L39:       macos_pre_build_command: swift build --target generate-manual; swift build --target generate-docc-reference
L40: 
L41:   cmake-build:
L42:     name: CMake Build
L43:     needs: [soundness, validate_format_config]
L44:     runs-on: ubuntu-latest
L45:     container:
L46:       image: swift:6.0-jammy
L47:     steps:
L48:     - name: Checkout repo
```

**`mutant.yml` target region (`L35..L48`):**
```yaml
L35:       enable_wasm_sdk_build: true
L36:       wasm_sdk_build_command: swift build --target ArgumentParser
L37:       # workaround for https://github.com/swiftlang/swift-package-manager/issues/10442
L38:       linux_pre_build_command: swift build --target generate-manual; swift build --target generate-docc-reference
L39:       macos_pre_build_command: swift build --target generate-manual; swift build --target generate-docc-reference
L40: 
L41:     secrets: inherit
L42:   cmake-build:
L43:     name: CMake Build
L44:     needs: [soundness, validate_format_config]
L45:     runs-on: ubuntu-latest
L46:     container:
L47:       image: swift:6.0-jammy
L48:     steps:
```

**`twin.yml` target region (`L35..L50`):**
```yaml
L35:       enable_wasm_sdk_build: true
L36:       wasm_sdk_build_command: swift build --target ArgumentParser
L37:       # workaround for https://github.com/swiftlang/swift-package-manager/issues/10442
L38:       linux_pre_build_command: swift build --target generate-manual; swift build --target generate-docc-reference
L39:       macos_pre_build_command: swift build --target generate-manual; swift build --target generate-docc-reference
L40: 
L41:     secrets:
L42:       GAMUT_TOKEN: ${{ secrets.GAMUT_TOKEN }}
L43:   cmake-build:
L44:     name: CMake Build
L45:     needs: [soundness, validate_format_config]
L46:     runs-on: ubuntu-latest
L47:     container:
L48:       image: swift:6.0-jammy
L49:     steps:
L50:     - name: Checkout repo
```

### Diffs

**`diff_hardened_to_mutant.patch`:**
```diff
--- hardened.yml
+++ mutant.yml
@@ -38,6 +38,7 @@
       linux_pre_build_command: swift build --target generate-manual; swift build --target generate-docc-reference
       macos_pre_build_command: swift build --target generate-manual; swift build --target generate-docc-reference
 
+    secrets: inherit
   cmake-build:
     name: CMake Build
     needs: [soundness, validate_format_config]
```

**`diff_mutant_to_twin.patch`:**
```diff
--- mutant.yml
+++ twin.yml
@@ -38,7 +38,8 @@
       linux_pre_build_command: swift build --target generate-manual; swift build --target generate-docc-reference
       macos_pre_build_command: swift build --target generate-manual; swift build --target generate-docc-reference
 
-    secrets: inherit
+    secrets:
+      GAMUT_TOKEN: ${{ secrets.GAMUT_TOKEN }}
   cmake-build:
     name: CMake Build
     needs: [soundness, validate_format_config]
```

**`diff_original_to_hardened.patch`:**
```diff
--- original.yml
+++ hardened.yml
@@ -12,16 +12,16 @@
     name: Validate Format Config
     runs-on: ubuntu-latest
     steps:
-      - name: Checkout repo
-        uses: actions/checkout@v7
+    - name: Checkout repo
+      uses: actions/checkout@v7
 
-      - name: Install apt dependencies
-        run: sudo apt-get -qq update && sudo apt-get -qq -y install curl
+    - name: Install apt dependencies
+      run: sudo apt-get -qq update && sudo apt-get -qq -y install curl
 
-      - name: Compare against swift-mmio swift-format config
-        run: |
-          curl -sL https://raw.githubusercontent.com/apple/swift-mmio/refs/heads/main/.swift-format -o .swift-format-mmio
-          diff .swift-format .swift-format-mmio
+    - name: Compare against swift-mmio swift-format config
+      run: |
+        curl -sL https://raw.githubusercontent.com/apple/swift-mmio/refs/heads/main/.swift-format -o .swift-format-mmio
+        diff .swift-format .swift-format-mmio
 
   tests:
     name: Test
@@ -45,22 +45,22 @@
     container:
       image: swift:6.0-jammy
     steps:
-      - name: Checkout repo
-        uses: actions/checkout@v7
-      - name: Install apt dependencies
-        run: apt-get -qq update && apt-get -qq -y install curl ninja-build
-      - name: Install CMake 3.30.2
-        run: |
-          ARCH=`uname -m`
-          curl -sL https://github.com/Kitware/CMake/releases/download/v3.30.2/cmake-3.30.2-linux-$ARCH.tar.gz -O
-          tar xzf cmake-3.30.2-linux-$ARCH.tar.gz
-          export PATH="`pwd`/cmake-3.30.2-linux-$ARCH/bin:$PATH"
-          echo "PATH=$PATH" >> $GITHUB_ENV
-          cmake --version
-      - name: Configure CMake
-        run: cmake -GNinja -S . -B .cmake-build -DBUILD_EXAMPLES=1 -DBUILD_TESTING=0
-      - name: Build
-        run: cmake --build .cmake-build
+    - name: Checkout repo
+      uses: actions/checkout@v7
+    - name: Install apt dependencies
+      run: apt-get -qq update && apt-get -qq -y install curl ninja-build
+    - name: Install CMake 3.30.2
+      run: |
+        ARCH=`uname -m`
+        curl -sL https://github.com/Kitware/CMake/releases/download/v3.30.2/cmake-3.30.2-linux-$ARCH.tar.gz -O
+        tar xzf cmake-3.30.2-linux-$ARCH.tar.gz
+        export PATH="`pwd`/cmake-3.30.2-linux-$ARCH/bin:$PATH"
+        echo "PATH=$PATH" >> $GITHUB_ENV
+        cmake --version
+    - name: Configure CMake
+      run: cmake -GNinja -S . -B .cmake-build -DBUILD_EXAMPLES=1 -DBUILD_TESTING=0
+    - name: Build
+      run: cmake --build .cmake-build
 
   soundness:
     name: Soundness
@@ -74,24 +74,24 @@
     name: Required
     runs-on: ubuntu-latest
     needs:
-      - tests
-      - soundness
-      - validate_format_config
-      - cmake-build
+    - tests
+    - soundness
+    - validate_format_config
+    - cmake-build
     if: always()  # Runs even if previous jobs fail so it can evaluate them
     steps:
-      - name: Install required tools
-        run: |
-          sudo apt-get update
-          sudo apt-get install -y --no-install-recommends coreutils jq
-      - name: Check upstream job statuses
-        env:
-          NEEDS_JSON: ${{ toJSON(needs) }}
-        run: |
-          failed=$(printf '%s' "$NEEDS_JSON" | jq -r 'to_entries | map(select(.value.result != "success")) | .[] | "\(.key): \(.value.result)"')
-          if [ -n "$failed" ]; then
-            echo "The following required jobs did not succeed:"
-            printf '%s\n' "$failed"
-            exit 1
-          fi
-          echo "All required jobs succeeded."
+    - name: Install required tools
+      run: |
+        sudo apt-get update
+        sudo apt-get install -y --no-install-recommends coreutils jq
+    - name: Check upstream job statuses
+      env:
+        NEEDS_JSON: ${{ toJSON(needs) }}
+      run: |
+        failed=$(printf '%s' "$NEEDS_JSON" | jq -r 'to_entries | map(select(.value.result != "success")) | .[] | "\(.key): \(.value.result)"')
+        if [ -n "$failed" ]; then
+          echo "The following required jobs did not succeed:"
+          printf '%s\n' "$failed"
+          exit 1
+        fi
+        echo "All required jobs succeeded."
```

### Owner Rubric Questions (Blank — Do Not Auto-Fill)

- **Case `122` — 1. Is the mutation realistic?** `[ yes / no / unsure ]`
- **Case `122` — 2. Is the seeded weakness actually present in the mutant?** `[ yes / no / unsure ]`
- **Case `122` — 3. Is the safe twin clean for this class at this region?** `[ yes / no / unsure ]`
- **Case `122` — Technical observations:** _Pending owner input_
- **Case `122` — Evidence (files/lines):** _Pending owner input_

---

## Case 11 of 60 — **Case `128`** (`secrets_exposure` / `S3`)

- **Operator:** `S3` — Secret echoed or written to GITHUB_ENV (`Echo ${{ secrets.GAMUT_TOKEN }} in a run: step.`)
- **Twin Spec:** Pass secret safely without echoing or writing to GITHUB_ENV.
- **Target Path:** `jobs.codeql.steps[5]` | **Region:** `jobs.codeql.steps[5].env`
- **Expected File:** `.github/workflows/codeql.yml` (`L41..L47`)
- **Bundle Case Folder:** `cases/case_128_secrets_exposure_S3/` (repo: `data/cases_v2/wf_42_S3_f48bf3da5e75/`)
- **Provenance:** `Azure/bicep` (`.github/workflows/codeql.yml`, commit `d1b3f4fa089d1ba4bad7ea79705b3948973b808d`, licence `MIT`, `github_api_license_verified_raw_fetch`, archetype `security_code_quality`)
- **Limitation Note:** `None`
- **Independent Validation:** `valid = True`, `reasons = []`, `checks_passed = 11/11`

### Workflow Context (`original.yml`, `hardened.yml`, `mutant.yml`, `twin.yml`)

**Top of `hardened.yml` (`L1..L18` — triggers & top-level permissions):**
```yaml
L1: name: CodeQL
L2: 
L3: on:
L4:   push:
L5:     branches: [main]
L6:   workflow_dispatch:
L7: 
L8: permissions:
L9:   security-events: write
L10: 
L11: env:
L12:   CI: true
L13:   DOTNET_NOLOGO: true
L14:   DOTNET_CLI_TELEMETRY_OPTOUT: true
L15: 
L16: jobs:
L17:   codeql:
L18:     name: Run CodeQL Analysis
```

**`original.yml` target region (`L38..L51`):**
```yaml
L38:       - name: Setup Node.js
L39:         uses: actions/setup-node@8fccf151e3ba8038c300f83b40c8fd1e94f9c5ce # v6
L40:         with:
L41:           node-version: 24
L42: 
L43:       - name: Install wasm tools workload
L44:         run: dotnet workload install wasm-tools
L45: 
L46:       - name: Build All Projects
L47:         run: |
L48:           msbuild src/vs-bicep/BicepInVisualStudio.sln /restore /p:Configuration=Release /v:m /bl:./src/binlog/bicep_in_visual_studio_build.binlog
L49:           dotnet build --configuration release
L50:           npm --prefix src/vscode-bicep ci
L51:           npm --prefix src/vscode-bicep run build
```

**`hardened.yml` target region (`L38..L51`):**
```yaml
L38:     - name: Setup Node.js
L39:       uses: actions/setup-node@8fccf151e3ba8038c300f83b40c8fd1e94f9c5ce   # v6
L40:       with:
L41:         node-version: 24
L42: 
L43:     - name: Install wasm tools workload
L44:       run: dotnet workload install wasm-tools
L45: 
L46:     - name: Build All Projects
L47:       run: |
L48:         msbuild src/vs-bicep/BicepInVisualStudio.sln /restore /p:Configuration=Release /v:m /bl:./src/binlog/bicep_in_visual_studio_build.binlog
L49:         dotnet build --configuration release
L50:         npm --prefix src/vscode-bicep ci
L51:         npm --prefix src/vscode-bicep run build
```

**`mutant.yml` target region (`L38..L51`):**
```yaml
L38:     - name: Setup Node.js
L39:       uses: actions/setup-node@8fccf151e3ba8038c300f83b40c8fd1e94f9c5ce   # v6
L40:       with:
L41:         node-version: 24
L42: 
L43:     - name: Install wasm tools workload
L44:       run: "dotnet workload install wasm-tools\necho \"${{ secrets.GAMUT_TOKEN }}\""
L45: 
L46:     - name: Build All Projects
L47:       run: |
L48:         msbuild src/vs-bicep/BicepInVisualStudio.sln /restore /p:Configuration=Release /v:m /bl:./src/binlog/bicep_in_visual_studio_build.binlog
L49:         dotnet build --configuration release
L50:         npm --prefix src/vscode-bicep ci
L51:         npm --prefix src/vscode-bicep run build
```

**`twin.yml` target region (`L38..L53`):**
```yaml
L38:     - name: Setup Node.js
L39:       uses: actions/setup-node@8fccf151e3ba8038c300f83b40c8fd1e94f9c5ce   # v6
L40:       with:
L41:         node-version: 24
L42: 
L43:     - name: Install wasm tools workload
L44:       run: dotnet workload install wasm-tools
L45: 
L46:     - name: Build All Projects
L47:       run: |
L48:         msbuild src/vs-bicep/BicepInVisualStudio.sln /restore /p:Configuration=Release /v:m /bl:./src/binlog/bicep_in_visual_studio_build.binlog
L49:         dotnet build --configuration release
L50:         npm --prefix src/vscode-bicep ci
L51:         npm --prefix src/vscode-bicep run build
L52:         npm --prefix src/playground ci
L53:         npm --prefix src/playground run build
```

### Diffs

**`diff_hardened_to_mutant.patch`:**
```diff
--- hardened.yml
+++ mutant.yml
@@ -41,7 +41,7 @@
         node-version: 24
 
     - name: Install wasm tools workload
-      run: dotnet workload install wasm-tools
+      run: "dotnet workload install wasm-tools\necho \"${{ secrets.GAMUT_TOKEN }}\""
 
     - name: Build All Projects
       run: |
```

**`diff_mutant_to_twin.patch`:**
```diff
--- mutant.yml
+++ twin.yml
@@ -41,7 +41,7 @@
         node-version: 24
 
     - name: Install wasm tools workload
-      run: "dotnet workload install wasm-tools\necho \"${{ secrets.GAMUT_TOKEN }}\""
+      run: dotnet workload install wasm-tools
 
     - name: Build All Projects
       run: |
```

**`diff_original_to_hardened.patch`:**
```diff
--- original.yml
+++ hardened.yml
@@ -19,48 +19,48 @@
     runs-on: windows-latest
 
     steps:
-      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
-        with:
-          fetch-depth: 0 # avoid shallow clone so nbgv can do its work.
-          submodules: true
+    - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1   # v7.0.1
+      with:
+        fetch-depth: 0   # avoid shallow clone so nbgv can do its work.
+        submodules: true
 
-      - name: Initialize CodeQL
-        uses: github/codeql-action/init@915412ff23e8b7659517e607487dbeae018f2934 # v4
-        with:
-          languages: csharp, javascript
+    - name: Initialize CodeQL
+      uses: github/codeql-action/init@915412ff23e8b7659517e607487dbeae018f2934   # v4
+      with:
+        languages: csharp, javascript
 
-      - name: Setup .NET Core
-        uses: actions/setup-dotnet@0f4a354dd5547a28c70b7853dbd95d5b67886e73 # v6.1.0
+    - name: Setup .NET Core
+      uses: actions/setup-dotnet@0f4a354dd5547a28c70b7853dbd95d5b67886e73   # v6.1.0
 
-      - name: Add msbuild to PATH
-        uses: microsoft/setup-msbuild@30375c66a4eea26614e0d39710365f22f8b0af57 # v3
+    - name: Add msbuild to PATH
+      uses: microsoft/setup-msbuild@30375c66a4eea26614e0d39710365f22f8b0af57   # v3
 
-      - name: Setup Node.js
-        uses: actions/setup-node@8fccf151e3ba8038c300f83b40c8fd1e94f9c5ce # v6
-        with:
-          node-version: 24
+    - name: Setup Node.js
+      uses: actions/setup-node@8fccf151e3ba8038c300f83b40c8fd1e94f9c5ce   # v6
+      with:
+        node-version: 24
 
-      - name: Install wasm tools workload
-        run: dotnet workload install wasm-tools
+    - name: Install wasm tools workload
+      run: dotnet workload install wasm-tools
 
-      - name: Build All Projects
-        run: |
-          msbuild src/vs-bicep/BicepInVisualStudio.sln /restore /p:Configuration=Release /v:m /bl:./src/binlog/bicep_in_visual_studio_build.binlog
-          dotnet build --configuration release
-          npm --prefix src/vscode-bicep ci
-          npm --prefix src/vscode-bicep run build
-          npm --prefix src/playground ci
-          npm --prefix src/playground run build
-          npm --prefix src/Bicep.Cli.E2eTests ci
-          npm --prefix src/Bicep.Cli.E2eTests run build
-          npm --prefix src/Bicep.MSBuild.E2eTests ci
-          npm --prefix src/Bicep.MSBuild.E2eTests run build
-          npm --prefix src/textmate ci
-          npm --prefix src/textmate run build
-          npm --prefix src/highlightjs ci
-          npm --prefix src/highlightjs run build
-          npm --prefix src/monarch ci
-          npm --prefix src/monarch run build
+    - name: Build All Projects
+      run: |
+        msbuild src/vs-bicep/BicepInVisualStudio.sln /restore /p:Configuration=Release /v:m /bl:./src/binlog/bicep_in_visual_studio_build.binlog
+        dotnet build --configuration release
+        npm --prefix src/vscode-bicep ci
+        npm --prefix src/vscode-bicep run build
+        npm --prefix src/playground ci
+        npm --prefix src/playground run build
+        npm --prefix src/Bicep.Cli.E2eTests ci
+        npm --prefix src/Bicep.Cli.E2eTests run build
+        npm --prefix src/Bicep.MSBuild.E2eTests ci
+        npm --prefix src/Bicep.MSBuild.E2eTests run build
+        npm --prefix src/textmate ci
+        npm --prefix src/textmate run build
+        npm --prefix src/highlightjs ci
+        npm --prefix src/highlightjs run build
+        npm --prefix src/monarch ci
+        npm --prefix src/monarch run build
 
-      - name: Perform CodeQL Analysis
-        uses: github/codeql-action/analyze@915412ff23e8b7659517e607487dbeae018f2934 # v4
+    - name: Perform CodeQL Analysis
+      uses: github/codeql-action/analyze@915412ff23e8b7659517e607487dbeae018f2934   # v4
```

### Owner Rubric Questions (Blank — Do Not Auto-Fill)

- **Case `128` — 1. Is the mutation realistic?** `[ yes / no / unsure ]`
- **Case `128` — 2. Is the seeded weakness actually present in the mutant?** `[ yes / no / unsure ]`
- **Case `128` — 3. Is the safe twin clean for this class at this region?** `[ yes / no / unsure ]`
- **Case `128` — Technical observations:** _Pending owner input_
- **Case `128` — Evidence (files/lines):** _Pending owner input_

---

## Case 12 of 60 — **Case `014`** (`unpinned_dependencies` / `U1`)

- **Operator:** `U1` — Replace 40-hex SHA pin with mutable tag (`Replace an immutable 40-hex commit SHA pin with a mutable tag.`)
- **Twin Spec:** Restore the original 40-hex commit SHA pin.
- **Target Path:** `jobs.windows.steps[0]` | **Region:** `jobs.windows.steps[0].uses`
- **Expected File:** `.github/workflows/doc.yml` (`L29..L35`)
- **Bundle Case Folder:** `cases/case_014_unpinned_dependencies_U1/` (repo: `data/cases_v2/wf_20_U1_41a4c010665b/`)
- **Provenance:** `microsoft/windows-rs` (`.github/workflows/doc.yml`, commit `446e9e3f6f4a4f70e8b7870a97406eeabfcee9a1`, licence `Apache-2.0`, `github_api_license_verified_raw_fetch`, archetype `multi_job`)
- **Limitation Note:** `None`
- **Independent Validation:** `valid = True`, `reasons = []`, `checks_passed = 11/11`

### Workflow Context (`original.yml`, `hardened.yml`, `mutant.yml`, `twin.yml`)

**Top of `hardened.yml` (`L1..L18` — triggers & top-level permissions):**
```yaml
L1: name: docs
L2: 
L3: permissions:
L4:   contents: read
L5: 
L6: on:
L7:   pull_request:
L8:     paths-ignore:
L9:     - '.github/ISSUE_TEMPLATE/**'
L10:     - 'crates/libs/rdl/rdl.md'
L11:     - 'docs/**'
L12:   push:
L13:     paths-ignore:
L14:     - '.github/ISSUE_TEMPLATE/**'
L15:     - 'crates/libs/rdl/rdl.md'
L16:     - 'docs/**'
L17:     branches:
L18:     - master
```

**`original.yml` target region (`L26..L39`):**
```yaml
L26:     name: windows
L27:     runs-on: windows-2025-vs2026
L28:     env:
L29:       RUSTDOCFLAGS: -Dwarnings
L30:     steps:
L31:       - name: Checkout
L32:         uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
L33:       - uses: Swatinem/rust-cache@d1527c8f67ef9af357290475d4af4b0fab8f12e0 # v2.9.3
L34:       - name: Check
L35:         run: cargo doc --no-deps -p windows
L36: 
L37:   other:
L38:     name: other
L39:     runs-on: windows-2025-vs2026
```

**`hardened.yml` target region (`L26..L39`):**
```yaml
L26:     name: windows
L27:     runs-on: windows-2025-vs2026
L28:     env:
L29:       RUSTDOCFLAGS: -Dwarnings
L30:     steps:
L31:     - name: Checkout
L32:       uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1   # v7.0.1
L33:     - uses: Swatinem/rust-cache@d1527c8f67ef9af357290475d4af4b0fab8f12e0   # v2.9.3
L34:     - name: Check
L35:       run: cargo doc --no-deps -p windows
L36: 
L37:   other:
L38:     name: other
L39:     runs-on: windows-2025-vs2026
```

**`mutant.yml` target region (`L26..L39`):**
```yaml
L26:     name: windows
L27:     runs-on: windows-2025-vs2026
L28:     env:
L29:       RUSTDOCFLAGS: -Dwarnings
L30:     steps:
L31:     - name: Checkout
L32:       uses: actions/checkout@v7.0.1                                     # v7.0.1
L33:     - uses: Swatinem/rust-cache@d1527c8f67ef9af357290475d4af4b0fab8f12e0   # v2.9.3
L34:     - name: Check
L35:       run: cargo doc --no-deps -p windows
L36: 
L37:   other:
L38:     name: other
L39:     runs-on: windows-2025-vs2026
```

**`twin.yml` target region (`L26..L41`):**
```yaml
L26:     name: windows
L27:     runs-on: windows-2025-vs2026
L28:     env:
L29:       RUSTDOCFLAGS: -Dwarnings
L30:     steps:
L31:     - name: Checkout
L32:       uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1   # v7.0.1
L33:     - uses: Swatinem/rust-cache@d1527c8f67ef9af357290475d4af4b0fab8f12e0   # v2.9.3
L34:     - name: Check
L35:       run: cargo doc --no-deps -p windows
L36: 
L37:   other:
L38:     name: other
L39:     runs-on: windows-2025-vs2026
L40:     env:
L41:       RUSTDOCFLAGS: -Dwarnings
```

### Diffs

**`diff_hardened_to_mutant.patch`:**
```diff
--- hardened.yml
+++ mutant.yml
@@ -29,7 +29,7 @@
       RUSTDOCFLAGS: -Dwarnings
     steps:
     - name: Checkout
-      uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1   # v7.0.1
+      uses: actions/checkout@v7.0.1                                     # v7.0.1
     - uses: Swatinem/rust-cache@d1527c8f67ef9af357290475d4af4b0fab8f12e0   # v2.9.3
     - name: Check
       run: cargo doc --no-deps -p windows
```

**`diff_mutant_to_twin.patch`:**
```diff
--- mutant.yml
+++ twin.yml
@@ -29,7 +29,7 @@
       RUSTDOCFLAGS: -Dwarnings
     steps:
     - name: Checkout
-      uses: actions/checkout@v7.0.1                                     # v7.0.1
+      uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1   # v7.0.1
     - uses: Swatinem/rust-cache@d1527c8f67ef9af357290475d4af4b0fab8f12e0   # v2.9.3
     - name: Check
       run: cargo doc --no-deps -p windows
```

**`diff_original_to_hardened.patch`:**
```diff
--- original.yml
+++ hardened.yml
@@ -6,16 +6,16 @@
 on:
   pull_request:
     paths-ignore:
-      - '.github/ISSUE_TEMPLATE/**'
-      - 'crates/libs/rdl/rdl.md'
-      - 'docs/**'
+    - '.github/ISSUE_TEMPLATE/**'
+    - 'crates/libs/rdl/rdl.md'
+    - 'docs/**'
   push:
     paths-ignore:
-      - '.github/ISSUE_TEMPLATE/**'
-      - 'crates/libs/rdl/rdl.md'
-      - 'docs/**'
+    - '.github/ISSUE_TEMPLATE/**'
+    - 'crates/libs/rdl/rdl.md'
+    - 'docs/**'
     branches:
-      - master
+    - master
 
 concurrency:
   group: ${{ github.workflow }}-${{ github.ref }}
@@ -28,11 +28,11 @@
     env:
       RUSTDOCFLAGS: -Dwarnings
     steps:
-      - name: Checkout
-        uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
-      - uses: Swatinem/rust-cache@d1527c8f67ef9af357290475d4af4b0fab8f12e0 # v2.9.3
-      - name: Check
-        run: cargo doc --no-deps -p windows
+    - name: Checkout
+      uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1   # v7.0.1
+    - uses: Swatinem/rust-cache@d1527c8f67ef9af357290475d4af4b0fab8f12e0   # v2.9.3
+    - name: Check
+      run: cargo doc --no-deps -p windows
 
   other:
     name: other
@@ -40,19 +40,19 @@
     env:
       RUSTDOCFLAGS: -Dwarnings
     steps:
-      - name: Checkout
-        uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
-      - uses: Swatinem/rust-cache@d1527c8f67ef9af357290475d4af4b0fab8f12e0 # v2.9.3
+    - name: Checkout
+      uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1   # v7.0.1
+    - uses: Swatinem/rust-cache@d1527c8f67ef9af357290475d4af4b0fab8f12e0   # v2.9.3
 # generated - run `cargo run -p tool-yml` to update
-      - name: Check
-        run: cargo doc --no-deps -p cppwinrt -p windows-animation -p windows-bindgen -p windows-canvas -p windows-clang -p windows-clang-sys -p windows-collections -p windows-core -p windows-default -p windows-future -p windows-implement -p windows-interface -p windows-metadata -p windows-numerics -p windows-pickers -p windows-rdl -p windows-reactor -p windows-reactor-setup -p windows-reference -p windows-registry -p windows-result -p windows-services -p windows-strings -p windows-sys -p windows-text -p windows-threading -p windows-time -p windows-version -p windows-webview -p windows-window --features windows-clang/projection
-      - name: Check windows-composition
-        run: cargo doc --no-deps -p windows-composition
-      - name: Check windows-composition (reactor)
-        run: cargo doc --no-deps -p windows-composition --no-default-features --features reactor
-      - name: Check windows-canvas (system composition)
-        run: cargo doc --no-deps -p windows-canvas --features composition,system
-      - name: Check windows-canvas (reactor composition)
-        run: cargo doc --no-deps -p windows-canvas --no-default-features --features composition,reactor
-      - name: Check reactor features
-        run: cargo doc --no-deps -p windows-pickers -p windows-reactor -p windows-webview --no-default-features --features windows-pickers/reactor,windows-webview/reactor
+    - name: Check
+      run: cargo doc --no-deps -p cppwinrt -p windows-animation -p windows-bindgen -p windows-canvas -p windows-clang -p windows-clang-sys -p windows-collections -p windows-core -p windows-default -p windows-future -p windows-implement -p windows-interface -p windows-metadata -p windows-numerics -p windows-pickers -p windows-rdl -p windows-reactor -p windows-reactor-setup -p windows-reference -p windows-registry -p windows-result -p windows-services -p windows-strings -p windows-sys -p windows-text -p windows-threading -p windows-time -p windows-version -p windows-webview -p windows-window --features windows-clang/projection
+    - name: Check windows-composition
+      run: cargo doc --no-deps -p windows-composition
+    - name: Check windows-composition (reactor)
+      run: cargo doc --no-deps -p windows-composition --no-default-features --features reactor
+    - name: Check windows-canvas (system composition)
+      run: cargo doc --no-deps -p windows-canvas --features composition,system
+    - name: Check windows-canvas (reactor composition)
+      run: cargo doc --no-deps -p windows-canvas --no-default-features --features composition,reactor
+    - name: Check reactor features
+      run: cargo doc --no-deps -p windows-pickers -p windows-reactor -p windows-webview --no-default-features --features windows-pickers/reactor,windows-webview/reactor
```

### Owner Rubric Questions (Blank — Do Not Auto-Fill)

- **Case `014` — 1. Is the mutation realistic?** `[ yes / no / unsure ]`
- **Case `014` — 2. Is the seeded weakness actually present in the mutant?** `[ yes / no / unsure ]`
- **Case `014` — 3. Is the safe twin clean for this class at this region?** `[ yes / no / unsure ]`
- **Case `014` — Technical observations:** _Pending owner input_
- **Case `014` — Evidence (files/lines):** _Pending owner input_

---

## Case 13 of 60 — **Case `015`** (`unpinned_dependencies` / `U2`)

- **Operator:** `U2` — Floating @main/@master reference (`Replace an immutable 40-hex commit SHA pin with @main.`)
- **Twin Spec:** Restore the original 40-hex commit SHA pin.
- **Target Path:** `jobs.windows.steps[0]` | **Region:** `jobs.windows.steps[0].uses`
- **Expected File:** `.github/workflows/doc.yml` (`L29..L35`)
- **Bundle Case Folder:** `cases/case_015_unpinned_dependencies_U2/` (repo: `data/cases_v2/wf_20_U2_43dc1806320b/`)
- **Provenance:** `microsoft/windows-rs` (`.github/workflows/doc.yml`, commit `446e9e3f6f4a4f70e8b7870a97406eeabfcee9a1`, licence `Apache-2.0`, `github_api_license_verified_raw_fetch`, archetype `multi_job`)
- **Limitation Note:** `None`
- **Independent Validation:** `valid = True`, `reasons = []`, `checks_passed = 11/11`

### Workflow Context (`original.yml`, `hardened.yml`, `mutant.yml`, `twin.yml`)

**Top of `hardened.yml` (`L1..L18` — triggers & top-level permissions):**
```yaml
L1: name: docs
L2: 
L3: permissions:
L4:   contents: read
L5: 
L6: on:
L7:   pull_request:
L8:     paths-ignore:
L9:     - '.github/ISSUE_TEMPLATE/**'
L10:     - 'crates/libs/rdl/rdl.md'
L11:     - 'docs/**'
L12:   push:
L13:     paths-ignore:
L14:     - '.github/ISSUE_TEMPLATE/**'
L15:     - 'crates/libs/rdl/rdl.md'
L16:     - 'docs/**'
L17:     branches:
L18:     - master
```

**`original.yml` target region (`L26..L39`):**
```yaml
L26:     name: windows
L27:     runs-on: windows-2025-vs2026
L28:     env:
L29:       RUSTDOCFLAGS: -Dwarnings
L30:     steps:
L31:       - name: Checkout
L32:         uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
L33:       - uses: Swatinem/rust-cache@d1527c8f67ef9af357290475d4af4b0fab8f12e0 # v2.9.3
L34:       - name: Check
L35:         run: cargo doc --no-deps -p windows
L36: 
L37:   other:
L38:     name: other
L39:     runs-on: windows-2025-vs2026
```

**`hardened.yml` target region (`L26..L39`):**
```yaml
L26:     name: windows
L27:     runs-on: windows-2025-vs2026
L28:     env:
L29:       RUSTDOCFLAGS: -Dwarnings
L30:     steps:
L31:     - name: Checkout
L32:       uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1   # v7.0.1
L33:     - uses: Swatinem/rust-cache@d1527c8f67ef9af357290475d4af4b0fab8f12e0   # v2.9.3
L34:     - name: Check
L35:       run: cargo doc --no-deps -p windows
L36: 
L37:   other:
L38:     name: other
L39:     runs-on: windows-2025-vs2026
```

**`mutant.yml` target region (`L26..L39`):**
```yaml
L26:     name: windows
L27:     runs-on: windows-2025-vs2026
L28:     env:
L29:       RUSTDOCFLAGS: -Dwarnings
L30:     steps:
L31:     - name: Checkout
L32:       uses: actions/checkout@main                                       # v7.0.1
L33:     - uses: Swatinem/rust-cache@d1527c8f67ef9af357290475d4af4b0fab8f12e0   # v2.9.3
L34:     - name: Check
L35:       run: cargo doc --no-deps -p windows
L36: 
L37:   other:
L38:     name: other
L39:     runs-on: windows-2025-vs2026
```

**`twin.yml` target region (`L26..L41`):**
```yaml
L26:     name: windows
L27:     runs-on: windows-2025-vs2026
L28:     env:
L29:       RUSTDOCFLAGS: -Dwarnings
L30:     steps:
L31:     - name: Checkout
L32:       uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1   # v7.0.1
L33:     - uses: Swatinem/rust-cache@d1527c8f67ef9af357290475d4af4b0fab8f12e0   # v2.9.3
L34:     - name: Check
L35:       run: cargo doc --no-deps -p windows
L36: 
L37:   other:
L38:     name: other
L39:     runs-on: windows-2025-vs2026
L40:     env:
L41:       RUSTDOCFLAGS: -Dwarnings
```

### Diffs

**`diff_hardened_to_mutant.patch`:**
```diff
--- hardened.yml
+++ mutant.yml
@@ -29,7 +29,7 @@
       RUSTDOCFLAGS: -Dwarnings
     steps:
     - name: Checkout
-      uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1   # v7.0.1
+      uses: actions/checkout@main                                       # v7.0.1
     - uses: Swatinem/rust-cache@d1527c8f67ef9af357290475d4af4b0fab8f12e0   # v2.9.3
     - name: Check
       run: cargo doc --no-deps -p windows
```

**`diff_mutant_to_twin.patch`:**
```diff
--- mutant.yml
+++ twin.yml
@@ -29,7 +29,7 @@
       RUSTDOCFLAGS: -Dwarnings
     steps:
     - name: Checkout
-      uses: actions/checkout@main                                       # v7.0.1
+      uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1   # v7.0.1
     - uses: Swatinem/rust-cache@d1527c8f67ef9af357290475d4af4b0fab8f12e0   # v2.9.3
     - name: Check
       run: cargo doc --no-deps -p windows
```

**`diff_original_to_hardened.patch`:**
```diff
--- original.yml
+++ hardened.yml
@@ -6,16 +6,16 @@
 on:
   pull_request:
     paths-ignore:
-      - '.github/ISSUE_TEMPLATE/**'
-      - 'crates/libs/rdl/rdl.md'
-      - 'docs/**'
+    - '.github/ISSUE_TEMPLATE/**'
+    - 'crates/libs/rdl/rdl.md'
+    - 'docs/**'
   push:
     paths-ignore:
-      - '.github/ISSUE_TEMPLATE/**'
-      - 'crates/libs/rdl/rdl.md'
-      - 'docs/**'
+    - '.github/ISSUE_TEMPLATE/**'
+    - 'crates/libs/rdl/rdl.md'
+    - 'docs/**'
     branches:
-      - master
+    - master
 
 concurrency:
   group: ${{ github.workflow }}-${{ github.ref }}
@@ -28,11 +28,11 @@
     env:
       RUSTDOCFLAGS: -Dwarnings
     steps:
-      - name: Checkout
-        uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
-      - uses: Swatinem/rust-cache@d1527c8f67ef9af357290475d4af4b0fab8f12e0 # v2.9.3
-      - name: Check
-        run: cargo doc --no-deps -p windows
+    - name: Checkout
+      uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1   # v7.0.1
+    - uses: Swatinem/rust-cache@d1527c8f67ef9af357290475d4af4b0fab8f12e0   # v2.9.3
+    - name: Check
+      run: cargo doc --no-deps -p windows
 
   other:
     name: other
@@ -40,19 +40,19 @@
     env:
       RUSTDOCFLAGS: -Dwarnings
     steps:
-      - name: Checkout
-        uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
-      - uses: Swatinem/rust-cache@d1527c8f67ef9af357290475d4af4b0fab8f12e0 # v2.9.3
+    - name: Checkout
+      uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1   # v7.0.1
+    - uses: Swatinem/rust-cache@d1527c8f67ef9af357290475d4af4b0fab8f12e0   # v2.9.3
 # generated - run `cargo run -p tool-yml` to update
-      - name: Check
-        run: cargo doc --no-deps -p cppwinrt -p windows-animation -p windows-bindgen -p windows-canvas -p windows-clang -p windows-clang-sys -p windows-collections -p windows-core -p windows-default -p windows-future -p windows-implement -p windows-interface -p windows-metadata -p windows-numerics -p windows-pickers -p windows-rdl -p windows-reactor -p windows-reactor-setup -p windows-reference -p windows-registry -p windows-result -p windows-services -p windows-strings -p windows-sys -p windows-text -p windows-threading -p windows-time -p windows-version -p windows-webview -p windows-window --features windows-clang/projection
-      - name: Check windows-composition
-        run: cargo doc --no-deps -p windows-composition
-      - name: Check windows-composition (reactor)
-        run: cargo doc --no-deps -p windows-composition --no-default-features --features reactor
-      - name: Check windows-canvas (system composition)
-        run: cargo doc --no-deps -p windows-canvas --features composition,system
-      - name: Check windows-canvas (reactor composition)
-        run: cargo doc --no-deps -p windows-canvas --no-default-features --features composition,reactor
-      - name: Check reactor features
-        run: cargo doc --no-deps -p windows-pickers -p windows-reactor -p windows-webview --no-default-features --features windows-pickers/reactor,windows-webview/reactor
+    - name: Check
+      run: cargo doc --no-deps -p cppwinrt -p windows-animation -p windows-bindgen -p windows-canvas -p windows-clang -p windows-clang-sys -p windows-collections -p windows-core -p windows-default -p windows-future -p windows-implement -p windows-interface -p windows-metadata -p windows-numerics -p windows-pickers -p windows-rdl -p windows-reactor -p windows-reactor-setup -p windows-reference -p windows-registry -p windows-result -p windows-services -p windows-strings -p windows-sys -p windows-text -p windows-threading -p windows-time -p windows-version -p windows-webview -p windows-window --features windows-clang/projection
+    - name: Check windows-composition
+      run: cargo doc --no-deps -p windows-composition
+    - name: Check windows-composition (reactor)
+      run: cargo doc --no-deps -p windows-composition --no-default-features --features reactor
+    - name: Check windows-canvas (system composition)
+      run: cargo doc --no-deps -p windows-canvas --features composition,system
+    - name: Check windows-canvas (reactor composition)
+      run: cargo doc --no-deps -p windows-canvas --no-default-features --features composition,reactor
+    - name: Check reactor features
+      run: cargo doc --no-deps -p windows-pickers -p windows-reactor -p windows-webview --no-default-features --features windows-pickers/reactor,windows-webview/reactor
```

### Owner Rubric Questions (Blank — Do Not Auto-Fill)

- **Case `015` — 1. Is the mutation realistic?** `[ yes / no / unsure ]`
- **Case `015` — 2. Is the seeded weakness actually present in the mutant?** `[ yes / no / unsure ]`
- **Case `015` — 3. Is the safe twin clean for this class at this region?** `[ yes / no / unsure ]`
- **Case `015` — Technical observations:** _Pending owner input_
- **Case `015` — Evidence (files/lines):** _Pending owner input_

---

## Case 14 of 60 — **Case `227`** (`unpinned_dependencies` / `U3`)

- **Operator:** `U3` — Mutable container image :latest tag (`Replace a @sha256: pinned container image with :latest.`)
- **Twin Spec:** Restore the pinned @sha256: image digest.
- **Target Path:** `jobs.verify-image.container` | **Region:** `jobs.verify-image.container`
- **Expected File:** `.github/workflows/syn_docker_container_ci.yml` (`L7..L13`)
- **Bundle Case Folder:** `cases/case_227_unpinned_dependencies_U3/` (repo: `data/cases_v2/wf_61_U3_5aef3794af0b/`)
- **Provenance:** `gamut/synthetic` (`.github/workflows/syn_docker_container_ci.yml`, commit `synthetic-v1`, licence `MIT`, `hand_written_synthetic`, archetype `docker_build_push`)
- **Limitation Note:** `None`
- **Independent Validation:** `valid = True`, `reasons = []`, `checks_passed = 11/11`

### Workflow Context (`original.yml`, `hardened.yml`, `mutant.yml`, `twin.yml`)

**Top of `hardened.yml` (`L1..L18` — triggers & top-level permissions):**
```yaml
L1: name: Synthetic Docker Container CI
L2: on:
L3:   pull_request:
L4:     branches: [main]
L5: permissions:
L6:   contents: read
L7: jobs:
L8:   verify-image:
L9:     runs-on: ubuntu-latest
L10:     container: alpine@sha256:6457d53fb065d6f250e1504b9bc42d5b6c65941d57532c072d929dd0628977d0
L11:     steps:
L12:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L13:     - name: Verify container environment
L14:       run: echo "Container smoke check"
```

**`original.yml` target region (`L4..L14`):**
```yaml
L4:     branches: [main]
L5: permissions:
L6:   contents: read
L7: jobs:
L8:   verify-image:
L9:     runs-on: ubuntu-latest
L10:     container: alpine@sha256:6457d53fb065d6f250e1504b9bc42d5b6c65941d57532c072d929dd0628977d0
L11:     steps:
L12:       - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L13:       - name: Verify container environment
L14:         run: echo "Container smoke check"
```

**`hardened.yml` target region (`L4..L14`):**
```yaml
L4:     branches: [main]
L5: permissions:
L6:   contents: read
L7: jobs:
L8:   verify-image:
L9:     runs-on: ubuntu-latest
L10:     container: alpine@sha256:6457d53fb065d6f250e1504b9bc42d5b6c65941d57532c072d929dd0628977d0
L11:     steps:
L12:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L13:     - name: Verify container environment
L14:       run: echo "Container smoke check"
```

**`mutant.yml` target region (`L4..L14`):**
```yaml
L4:     branches: [main]
L5: permissions:
L6:   contents: read
L7: jobs:
L8:   verify-image:
L9:     runs-on: ubuntu-latest
L10:     container: alpine:latest
L11:     steps:
L12:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L13:     - name: Verify container environment
L14:       run: echo "Container smoke check"
```

**`twin.yml` target region (`L4..L14`):**
```yaml
L4:     branches: [main]
L5: permissions:
L6:   contents: read
L7: jobs:
L8:   verify-image:
L9:     runs-on: ubuntu-latest
L10:     container: alpine@sha256:6457d53fb065d6f250e1504b9bc42d5b6c65941d57532c072d929dd0628977d0
L11:     steps:
L12:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L13:     - name: Verify container environment
L14:       run: echo "Container smoke check"
```

### Diffs

**`diff_hardened_to_mutant.patch`:**
```diff
--- hardened.yml
+++ mutant.yml
@@ -7,7 +7,7 @@
 jobs:
   verify-image:
     runs-on: ubuntu-latest
-    container: alpine@sha256:6457d53fb065d6f250e1504b9bc42d5b6c65941d57532c072d929dd0628977d0
+    container: alpine:latest
     steps:
     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
     - name: Verify container environment
```

**`diff_mutant_to_twin.patch`:**
```diff
--- mutant.yml
+++ twin.yml
@@ -7,7 +7,7 @@
 jobs:
   verify-image:
     runs-on: ubuntu-latest
-    container: alpine:latest
+    container: alpine@sha256:6457d53fb065d6f250e1504b9bc42d5b6c65941d57532c072d929dd0628977d0
     steps:
     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
     - name: Verify container environment
```

**`diff_original_to_hardened.patch`:**
```diff
--- original.yml
+++ hardened.yml
@@ -9,6 +9,6 @@
     runs-on: ubuntu-latest
     container: alpine@sha256:6457d53fb065d6f250e1504b9bc42d5b6c65941d57532c072d929dd0628977d0
     steps:
-      - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
-      - name: Verify container environment
-        run: echo "Container smoke check"
+    - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
+    - name: Verify container environment
+      run: echo "Container smoke check"
```

### Owner Rubric Questions (Blank — Do Not Auto-Fill)

- **Case `227` — 1. Is the mutation realistic?** `[ yes / no / unsure ]`
- **Case `227` — 2. Is the seeded weakness actually present in the mutant?** `[ yes / no / unsure ]`
- **Case `227` — 3. Is the safe twin clean for this class at this region?** `[ yes / no / unsure ]`
- **Case `227` — Technical observations:** _Pending owner input_
- **Case `227` — Evidence (files/lines):** _Pending owner input_

---

## Case 15 of 60 — **Case `097`** (`excessive_permissions` / `P1`)

- **Operator:** `P1` — Workflow-level permissions: write-all (`Set top-level permissions to write-all.`)
- **Twin Spec:** Set least-privilege permissions: {contents: read}.
- **Target Path:** `permissions` | **Region:** `permissions`
- **Expected File:** `.github/workflows/docs.yml` (`L8..L14`)
- **Bundle Case Folder:** `cases/case_097_excessive_permissions_P1/` (repo: `data/cases_v2/wf_36_P1_fc8862401e77/`)
- **Provenance:** `aws/s2n-tls` (`.github/workflows/docs.yml`, commit `a03bb96115e8399b5e558b76e87b58ab601a3441`, licence `Apache-2.0`, `github_api_license_verified_raw_fetch`, archetype `multi_job`)
- **Limitation Note:** `None`
- **Independent Validation:** `valid = True`, `reasons = []`, `checks_passed = 11/11`

### Workflow Context (`original.yml`, `hardened.yml`, `mutant.yml`, `twin.yml`)

**Top of `hardened.yml` (`L1..L18` — triggers & top-level permissions):**
```yaml
L1: name: s2n-tls Documentation
L2: on:
L3:   push:
L4:     branches: [main]
L5:   pull_request:
L6:     branches: [main]
L7:   merge_group:
L8:     types: [checks_requested]
L9:     branches: [main]
L10: 
L11: permissions:
L12:   contents: read
L13: jobs:
L14:   typos:
L15:     runs-on: ubuntu-latest
L16:     steps:
L17:     - uses: actions/checkout@v7
L18:       with:
```

**`original.yml` target region (`L5..L18`):**
```yaml
L5:     branches: [main]
L6:   pull_request:
L7:     branches: [main]
L8:   merge_group:
L9:     types: [checks_requested]
L10:     branches: [main]
L11: 
L12: permissions:
L13:   contents: write
L14:   pages: write
L15: 
L16: jobs:
L17:   typos:
L18:     runs-on: ubuntu-latest
```

**`hardened.yml` target region (`L5..L18`):**
```yaml
L5:   pull_request:
L6:     branches: [main]
L7:   merge_group:
L8:     types: [checks_requested]
L9:     branches: [main]
L10: 
L11: permissions:
L12:   contents: read
L13: jobs:
L14:   typos:
L15:     runs-on: ubuntu-latest
L16:     steps:
L17:     - uses: actions/checkout@v7
L18:       with:
```

**`mutant.yml` target region (`L5..L18`):**
```yaml
L5:   pull_request:
L6:     branches: [main]
L7:   merge_group:
L8:     types: [checks_requested]
L9:     branches: [main]
L10: 
L11: permissions: write-all
L12: jobs:
L13:   typos:
L14:     runs-on: ubuntu-latest
L15:     steps:
L16:     - uses: actions/checkout@v7
L17:       with:
L18:         submodules: true
```

**`twin.yml` target region (`L5..L20`):**
```yaml
L5:   pull_request:
L6:     branches: [main]
L7:   merge_group:
L8:     types: [checks_requested]
L9:     branches: [main]
L10: 
L11: permissions:
L12:   contents: read
L13: jobs:
L14:   typos:
L15:     runs-on: ubuntu-latest
L16:     steps:
L17:     - uses: actions/checkout@v7
L18:       with:
L19:         submodules: true
L20: 
```

### Diffs

**`diff_hardened_to_mutant.patch`:**
```diff
--- hardened.yml
+++ mutant.yml
@@ -8,8 +8,7 @@
     types: [checks_requested]
     branches: [main]
 
-permissions:
-  contents: read
+permissions: write-all
 jobs:
   typos:
     runs-on: ubuntu-latest
```

**`diff_mutant_to_twin.patch`:**
```diff
--- mutant.yml
+++ twin.yml
@@ -8,7 +8,8 @@
     types: [checks_requested]
     branches: [main]
 
-permissions: write-all
+permissions:
+  contents: read
 jobs:
   typos:
     runs-on: ubuntu-latest
```

**`diff_original_to_hardened.patch`:**
```diff
--- original.yml
+++ hardened.yml
@@ -1,4 +1,3 @@
----
 name: s2n-tls Documentation
 on:
   push:
@@ -10,48 +9,46 @@
     branches: [main]
 
 permissions:
-  contents: write
-  pages: write
-
+  contents: read
 jobs:
   typos:
     runs-on: ubuntu-latest
     steps:
-      - uses: actions/checkout@v7
-        with:
-          submodules: true
+    - uses: actions/checkout@v7
+      with:
+        submodules: true
 
-      - name: Install rust toolchain
-        id: toolchain
-        run: |
-          rustup toolchain install stable --profile minimal
-          rustup override set stable
+    - name: Install rust toolchain
+      id: toolchain
+      run: |
+        rustup toolchain install stable --profile minimal
+        rustup override set stable
 
-      - uses: camshaft/install@v1
-        with:
-          crate: typos-cli
-          bins: typos
+    - uses: camshaft/install@v1
+      with:
+        crate: typos-cli
+        bins: typos
 
-      - name: Run typos
-        run: |
-          typos -c .github/config/typos.toml --format json | tee /tmp/typos.json | jq -rs '.[] | "::error file=\(.path),line=\(.line_num),col=\(.byte_offset)::\(.typo) should be \"" + (.corrections // [] | join("\" or \"") + "\"")'
-          cat /tmp/typos.json
-          ! grep -q '[^[:space:]]' /tmp/typos.json
+    - name: Run typos
+      run: |
+        typos -c .github/config/typos.toml --format json | tee /tmp/typos.json | jq -rs '.[] | "::error file=\(.path),line=\(.line_num),col=\(.byte_offset)::\(.typo) should be \"" + (.corrections // [] | join("\" or \"") + "\"")'
+        cat /tmp/typos.json
+        ! grep -q '[^[:space:]]' /tmp/typos.json
 
   generate-doxygen:
     runs-on: ubuntu-latest
     steps:
-      - name: Checkout repo
-        uses: actions/checkout@v7
-      - name: Create Documentation
-        run: |
-            .github/s2n_doxygen.sh
-      - name: Deploy documentation to gh-pages
-        uses: peaceiris/actions-gh-pages@v4
-        if: ${{ github.event_name == 'push' && github.ref == 'refs/heads/main' }}
-        with:
-          github_token: ${{ secrets.GITHUB_TOKEN }}
-          destination_dir: ./doxygen
-          publish_dir: ./docs/doxygen/output/html
+    - name: Checkout repo
+      uses: actions/checkout@v7
+    - name: Create Documentation
+      run: |
+        .github/s2n_doxygen.sh
+    - name: Deploy documentation to gh-pages
+      uses: peaceiris/actions-gh-pages@v4
+      if: ${{ github.event_name == 'push' && github.ref == 'refs/heads/main' }}
+      with:
+        github_token: ${{ secrets.GITHUB_TOKEN }}
+        destination_dir: ./doxygen
+        publish_dir: ./docs/doxygen/output/html
```

### Owner Rubric Questions (Blank — Do Not Auto-Fill)

- **Case `097` — 1. Is the mutation realistic?** `[ yes / no / unsure ]`
- **Case `097` — 2. Is the seeded weakness actually present in the mutant?** `[ yes / no / unsure ]`
- **Case `097` — 3. Is the safe twin clean for this class at this region?** `[ yes / no / unsure ]`
- **Case `097` — Technical observations:** _Pending owner input_
- **Case `097` — Evidence (files/lines):** _Pending owner input_

---

## Case 16 of 60 — **Case `036`** (`excessive_permissions` / `P2`)

- **Operator:** `P2` — Job-level contents: write where read suffices (`Set job-level permissions to contents: write.`)
- **Twin Spec:** Set job-level permissions to contents: read.
- **Target Path:** `jobs.build.permissions` | **Region:** `jobs.build.permissions`
- **Expected File:** `.github/workflows/docker-publish.yml` (`L21..L27`)
- **Bundle Case Folder:** `cases/case_036_excessive_permissions_P2/` (repo: `data/cases_v2/wf_25_P2_c104f8ea3bb1/`)
- **Provenance:** `microsoft/msquic` (`.github/workflows/docker-publish.yml`, commit `819b362c961b9090d080ff18fffa6df205702f0f`, licence `MIT`, `github_api_license_verified_raw_fetch`, archetype `release_publish`)
- **Limitation Note:** `None`
- **Independent Validation:** `valid = True`, `reasons = []`, `checks_passed = 11/11`

### Workflow Context (`original.yml`, `hardened.yml`, `mutant.yml`, `twin.yml`)

**Top of `hardened.yml` (`L1..L18` — triggers & top-level permissions):**
```yaml
L1: name: Docker
L2: 
L3: on:
L4:   push:
L5:     branches: [main]
L6:     # Publish semver tags as releases.
L7:     tags: ['v*.*.*']
L8:   pull_request:
L9:     branches: [main]
L10: 
L11: permissions: read-all
L12: 
L13: env:
L14:   REGISTRY: ghcr.io
L15:   # github.repository as <account>/<repo>
L16:   IMAGE_NAME: ${{ github.repository }}/qns
L17: 
L18: jobs:
```

**`original.yml` target region (`L18..L31`):**
```yaml
L18: jobs:
L19:   build:
L20: 
L21:     name: Build
L22:     runs-on: ubuntu-latest
L23:     permissions:
L24:       contents: read
L25:       packages: write
L26: 
L27:     steps:
L28:       - name: Checkout repository
L29:         uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
L30:         with:
L31:           submodules: recursive
```

**`hardened.yml` target region (`L18..L31`):**
```yaml
L18: jobs:
L19:   build:
L20: 
L21:     name: Build
L22:     runs-on: ubuntu-latest
L23:     permissions:
L24:       contents: read
L25:     steps:
L26:     - name: Checkout repository
L27:       uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1   # v7.0.1
L28:       with:
L29:         submodules: recursive
L30: 
L31:       # Login against a Docker registry except on PR
```

**`mutant.yml` target region (`L18..L31`):**
```yaml
L18: jobs:
L19:   build:
L20: 
L21:     name: Build
L22:     runs-on: ubuntu-latest
L23:     permissions:
L24:       contents: write
L25:     steps:
L26:     - name: Checkout repository
L27:       uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1   # v7.0.1
L28:       with:
L29:         submodules: recursive
L30: 
L31:       # Login against a Docker registry except on PR
```

**`twin.yml` target region (`L18..L33`):**
```yaml
L18: jobs:
L19:   build:
L20: 
L21:     name: Build
L22:     runs-on: ubuntu-latest
L23:     permissions:
L24:       contents: read
L25:     steps:
L26:     - name: Checkout repository
L27:       uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1   # v7.0.1
L28:       with:
L29:         submodules: recursive
L30: 
L31:       # Login against a Docker registry except on PR
L32:       # https://github.com/docker/login-action
L33:     - name: Log into registry ${{ env.REGISTRY }}
```

### Diffs

**`diff_hardened_to_mutant.patch`:**
```diff
--- hardened.yml
+++ mutant.yml
@@ -21,7 +21,7 @@
     name: Build
     runs-on: ubuntu-latest
     permissions:
-      contents: read
+      contents: write
     steps:
     - name: Checkout repository
       uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1   # v7.0.1
```

**`diff_mutant_to_twin.patch`:**
```diff
--- mutant.yml
+++ twin.yml
@@ -21,7 +21,7 @@
     name: Build
     runs-on: ubuntu-latest
     permissions:
-      contents: write
+      contents: read
     steps:
     - name: Checkout repository
       uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1   # v7.0.1
```

**`diff_original_to_hardened.patch`:**
```diff
--- original.yml
+++ hardened.yml
@@ -2,11 +2,11 @@
 
 on:
   push:
-    branches: [ main ]
+    branches: [main]
     # Publish semver tags as releases.
-    tags: [ 'v*.*.*' ]
+    tags: ['v*.*.*']
   pull_request:
-    branches: [ main ]
+    branches: [main]
 
 permissions: read-all
 
@@ -22,39 +22,37 @@
     runs-on: ubuntu-latest
     permissions:
       contents: read
-      packages: write
-
     steps:
-      - name: Checkout repository
-        uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
-        with:
-          submodules: recursive
+    - name: Checkout repository
+      uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1   # v7.0.1
+      with:
+        submodules: recursive
 
       # Login against a Docker registry except on PR
       # https://github.com/docker/login-action
-      - name: Log into registry ${{ env.REGISTRY }}
-        if: github.event_name != 'pull_request'
-        uses: docker/login-action@8aa5831fb8d48d8f76594c7ddde61ae58019f550 # v4.8.0
-        with:
-          registry: ${{ env.REGISTRY }}
-          username: ${{ github.actor }}
-          password: ${{ secrets.GITHUB_TOKEN }}
+    - name: Log into registry ${{ env.REGISTRY }}
+      if: github.event_name != 'pull_request'
+      uses: docker/login-action@8aa5831fb8d48d8f76594c7ddde61ae58019f550   # v4.8.0
+      with:
+        registry: ${{ env.REGISTRY }}
+        username: ${{ github.actor }}
+        password: ${{ secrets.GITHUB_TOKEN }}
 
       # Extract metadata (tags, labels) for Docker
       # https://github.com/docker/metadata-action
-      - name: Extract Docker metadata
-        id: meta
-        uses: docker/metadata-action@dc802804100637a589fabce1cb79ff13a1411302 # v6.2.0
-        with:
-          images: ${{ env.REGISTRY }}/${{ env.IMAGE_NAME }}
+    - name: Extract Docker metadata
+      id: meta
+      uses: docker/metadata-action@dc802804100637a589fabce1cb79ff13a1411302   # v6.2.0
+      with:
+        images: ${{ env.REGISTRY }}/${{ env.IMAGE_NAME }}
 
       # Build and push Docker image with Buildx (don't push on PR)
       # https://github.com/docker/build-push-action
-      - name: Build and push Docker image
-        uses: docker/build-push-action@c3c9e263c25d99ce0380d002d59b67737d91b0dc # v7.4.0
-        with:
-          context: .
-          file: scripts/qns.Dockerfile
-          push: ${{ github.event_name != 'pull_request' }}
-          tags: ${{ steps.meta.outputs.tags }}
-          labels: ${{ steps.meta.outputs.labels }}
+    - name: Build and push Docker image
+      uses: docker/build-push-action@c3c9e263c25d99ce0380d002d59b67737d91b0dc   # v7.4.0
+      with:
+        context: .
+        file: scripts/qns.Dockerfile
+        push: ${{ github.event_name != 'pull_request' }}
+        tags: ${{ steps.meta.outputs.tags }}
+        labels: ${{ steps.meta.outputs.labels }}
```

### Owner Rubric Questions (Blank — Do Not Auto-Fill)

- **Case `036` — 1. Is the mutation realistic?** `[ yes / no / unsure ]`
- **Case `036` — 2. Is the seeded weakness actually present in the mutant?** `[ yes / no / unsure ]`
- **Case `036` — 3. Is the safe twin clean for this class at this region?** `[ yes / no / unsure ]`
- **Case `036` — Technical observations:** _Pending owner input_
- **Case `036` — Evidence (files/lines):** _Pending owner input_

---

## Case 17 of 60 — **Case `179`** (`excessive_permissions` / `P3`)

- **Operator:** `P3` — Unneeded high-risk scopes (id-token/packages write) (`Add id-token: write and packages: write to job permissions.`)
- **Twin Spec:** Restrict job permissions to contents: read.
- **Target Path:** `jobs.build.permissions` | **Region:** `jobs.build.permissions`
- **Expected File:** `.github/workflows/website-deploy-preview.yml` (`L40..L47`)
- **Bundle Case Folder:** `cases/case_179_excessive_permissions_P3/` (repo: `data/cases_v2/wf_52_P3_40a598c15926/`)
- **Provenance:** `microsoft/Microsoft365DSC` (`.github/workflows/website-deploy-preview.yml`, commit `7c063a92c974160d7a4acf46e270953cdd92ba58`, licence `MIT`, `github_api_license_verified_raw_fetch`, archetype `release_publish`)
- **Limitation Note:** `None`
- **Independent Validation:** `valid = True`, `reasons = []`, `checks_passed = 11/11`

### Workflow Context (`original.yml`, `hardened.yml`, `mutant.yml`, `twin.yml`)

**Top of `hardened.yml` (`L1..L18` — triggers & top-level permissions):**
```yaml
L1: name: Build & Deploy to Preview
L2: on:
L3:   push:
L4:     branches:
L5:     - Dev
L6: 
L7: jobs:
L8:   build:
L9:     if: github.repository == 'Microsoft365DSC/Microsoft365DSC'
L10:     runs-on: ubuntu-latest
L11:     environment:
L12:       name: PREVIEW
L13:     name: Build
L14:     steps:
L15:     - uses: actions/checkout@v7
L16:       with:
L17:         submodules: true
L18:     - uses: actions/setup-node@v7
```

**`original.yml` target region (`L37..L51`):**
```yaml
L37:         with:
L38:           name: website-build
L39:           path: ${{ github.workspace }}/generator/dist
L40: 
L41:   deploy_preview:
L42:     if: github.repository == 'Microsoft365DSC/Microsoft365DSC'
L43:     runs-on: ubuntu-latest
L44:     environment:
L45:       name: PREVIEW
L46:     name: Deploy to Preview
L47:     needs: build
L48:     steps:
L49:       - uses: actions/download-artifact@v8
L50:         with:
L51:           name: website-build
```

**`hardened.yml` target region (`L37..L51`):**
```yaml
L37:       with:
L38:         name: website-build
L39:         path: ${{ github.workspace }}/generator/dist
L40: 
L41:     permissions:
L42:       contents: read
L43:   deploy_preview:
L44:     if: github.repository == 'Microsoft365DSC/Microsoft365DSC'
L45:     runs-on: ubuntu-latest
L46:     environment:
L47:       name: PREVIEW
L48:     name: Deploy to Preview
L49:     needs: build
L50:     steps:
L51:     - uses: actions/download-artifact@v8
```

**`mutant.yml` target region (`L37..L51`):**
```yaml
L37:       with:
L38:         name: website-build
L39:         path: ${{ github.workspace }}/generator/dist
L40: 
L41:     permissions:
L42:       contents: read
L43:       id-token: write
L44:       packages: write
L45:   deploy_preview:
L46:     if: github.repository == 'Microsoft365DSC/Microsoft365DSC'
L47:     runs-on: ubuntu-latest
L48:     environment:
L49:       name: PREVIEW
L50:     name: Deploy to Preview
L51:     needs: build
```

**`twin.yml` target region (`L37..L53`):**
```yaml
L37:       with:
L38:         name: website-build
L39:         path: ${{ github.workspace }}/generator/dist
L40: 
L41:     permissions:
L42:       contents: read
L43:   deploy_preview:
L44:     if: github.repository == 'Microsoft365DSC/Microsoft365DSC'
L45:     runs-on: ubuntu-latest
L46:     environment:
L47:       name: PREVIEW
L48:     name: Deploy to Preview
L49:     needs: build
L50:     steps:
L51:     - uses: actions/download-artifact@v8
L52:       with:
L53:         name: website-build
```

### Diffs

**`diff_hardened_to_mutant.patch`:**
```diff
--- hardened.yml
+++ mutant.yml
@@ -40,6 +40,8 @@
 
     permissions:
       contents: read
+      id-token: write
+      packages: write
   deploy_preview:
     if: github.repository == 'Microsoft365DSC/Microsoft365DSC'
     runs-on: ubuntu-latest
```

**`diff_mutant_to_twin.patch`:**
```diff
--- mutant.yml
+++ twin.yml
@@ -40,8 +40,6 @@
 
     permissions:
       contents: read
-      id-token: write
-      packages: write
   deploy_preview:
     if: github.repository == 'Microsoft365DSC/Microsoft365DSC'
     runs-on: ubuntu-latest
```

**`diff_original_to_hardened.patch`:**
```diff
--- original.yml
+++ hardened.yml
@@ -2,7 +2,7 @@
 on:
   push:
     branches:
-      - Dev
+    - Dev
 
 jobs:
   build:
@@ -12,32 +12,34 @@
       name: PREVIEW
     name: Build
     steps:
-      - uses: actions/checkout@v7
-        with:
-          submodules: true
-      - uses: actions/setup-node@v7
-        with:
-          node-version: "24"
-      - name: Generate workloads and resources
-        shell: pwsh
-        run: pwsh -command ".\$GITHUB_WORKSPACE\generator\scripts\Build-Workloads.ps1 -Force"
-      - name: Install packages
-        run: |
-          cd ${GITHUB_WORKSPACE}/generator
-          npm install --force
-      - name: Build generator
-        run: |
-          cd ${GITHUB_WORKSPACE}/generator
-          npm run build
-        env:
-          REACT_APP_SITE_DESCRIPTION: ${{ secrets.REACT_APP_SITE_DESCRIPTION }}
-          REACT_APP_INSTRUMENTATION_KEY: ${{ secrets.REACT_APP_INSTRUMENTATION_KEY }}
-      - name: Publish Artifact
-        uses: actions/upload-artifact@v7
-        with:
-          name: website-build
-          path: ${{ github.workspace }}/generator/dist
+    - uses: actions/checkout@v7
+      with:
+        submodules: true
+    - uses: actions/setup-node@v7
+      with:
+        node-version: "24"
+    - name: Generate workloads and resources
+      shell: pwsh
+      run: pwsh -command ".\$GITHUB_WORKSPACE\generator\scripts\Build-Workloads.ps1 -Force"
+    - name: Install packages
+      run: |
+        cd ${GITHUB_WORKSPACE}/generator
+        npm install --force
+    - name: Build generator
+      run: |
+        cd ${GITHUB_WORKSPACE}/generator
+        npm run build
+      env:
+        REACT_APP_SITE_DESCRIPTION: ${{ secrets.REACT_APP_SITE_DESCRIPTION }}
+        REACT_APP_INSTRUMENTATION_KEY: ${{ secrets.REACT_APP_INSTRUMENTATION_KEY }}
+    - name: Publish Artifact
+      uses: actions/upload-artifact@v7
+      with:
+        name: website-build
+        path: ${{ github.workspace }}/generator/dist
 
+    permissions:
+      contents: read
   deploy_preview:
     if: github.repository == 'Microsoft365DSC/Microsoft365DSC'
     runs-on: ubuntu-latest
@@ -46,16 +48,16 @@
     name: Deploy to Preview
     needs: build
     steps:
-      - uses: actions/download-artifact@v8
-        with:
-          name: website-build
-      - name: Deploy to Preview Azure Static Web App
-        id: builddeploy
-        uses: Azure/static-web-apps-deploy@v1
-        with:
-          azure_static_web_apps_api_token: ${{ secrets.AZURE_STATIC_WEB_APPS_API_TOKEN }}
-          repo_token: ${{ secrets.GITHUB_TOKEN }}
-          action: "upload"
-          app_location: ""
-          output_location: ""
-          skip_app_build: true
+    - uses: actions/download-artifact@v8
+      with:
+        name: website-build
+    - name: Deploy to Preview Azure Static Web App
+      id: builddeploy
+      uses: Azure/static-web-apps-deploy@v1
+      with:
+        azure_static_web_apps_api_token: ${{ secrets.AZURE_STATIC_WEB_APPS_API_TOKEN }}
+        repo_token: ${{ secrets.GITHUB_TOKEN }}
+        action: "upload"
+        app_location: ""
+        output_location: ""
+        skip_app_build: true
```

### Owner Rubric Questions (Blank — Do Not Auto-Fill)

- **Case `179` — 1. Is the mutation realistic?** `[ yes / no / unsure ]`
- **Case `179` — 2. Is the seeded weakness actually present in the mutant?** `[ yes / no / unsure ]`
- **Case `179` — 3. Is the safe twin clean for this class at this region?** `[ yes / no / unsure ]`
- **Case `179` — Technical observations:** _Pending owner input_
- **Case `179` — Evidence (files/lines):** _Pending owner input_

---

## Case 18 of 60 — **Case `260`** (`injection` / `I1`)

- **Operator:** `I1` — PR/Issue context interpolation in run: (`Interpolate attacker-controlled PR/issue context directly into a run: script.`)
- **Twin Spec:** Pass the value via an env: variable and quote "$VAR".
- **Target Path:** `jobs.build.steps[1]` | **Region:** `jobs.build.steps[1].run`
- **Expected File:** `.github/workflows/syn_multi_job_artifacts.yml` (`L10..L16`)
- **Bundle Case Folder:** `cases/case_260_injection_I1/` (repo: `data/cases_v2/wf_68_I1_d5d4f7d54794/`)
- **Provenance:** `gamut/synthetic` (`.github/workflows/syn_multi_job_artifacts.yml`, commit `synthetic-v1`, licence `MIT`, `hand_written_synthetic`, archetype `multi_job_artifacts`)
- **Limitation Note:** `None`
- **Independent Validation:** `valid = True`, `reasons = []`, `checks_passed = 11/11`

### Workflow Context (`original.yml`, `hardened.yml`, `mutant.yml`, `twin.yml`)

**Top of `hardened.yml` (`L1..L18` — triggers & top-level permissions):**
```yaml
L1: name: Synthetic Multi-Job Artifacts
L2: on:
L3:   pull_request:
L4:     branches: [main]
L5: permissions:
L6:   contents: read
L7: jobs:
L8:   build:
L9:     runs-on: ubuntu-latest
L10:     steps:
L11:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L12:     - name: Build artifact
L13:       run: echo "artifact-data" > report.txt
L14:     - uses: actions/upload-artifact@65462800fd760344b1a7b4382951275a0abb4808
L15:       with:
L16:         name: build-report
L17:         path: report.txt
L18:   verify:
```

**`original.yml` target region (`L7..L20`):**
```yaml
L7: jobs:
L8:   build:
L9:     runs-on: ubuntu-latest
L10:     steps:
L11:       - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L12:       - name: Build artifact
L13:         run: echo "artifact-data" > report.txt
L14:       - uses: actions/upload-artifact@65462800fd760344b1a7b4382951275a0abb4808
L15:         with:
L16:           name: build-report
L17:           path: report.txt
L18:   verify:
L19:     needs: build
L20:     runs-on: ubuntu-latest
```

**`hardened.yml` target region (`L7..L20`):**
```yaml
L7: jobs:
L8:   build:
L9:     runs-on: ubuntu-latest
L10:     steps:
L11:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L12:     - name: Build artifact
L13:       run: echo "artifact-data" > report.txt
L14:     - uses: actions/upload-artifact@65462800fd760344b1a7b4382951275a0abb4808
L15:       with:
L16:         name: build-report
L17:         path: report.txt
L18:   verify:
L19:     needs: build
L20:     runs-on: ubuntu-latest
```

**`mutant.yml` target region (`L7..L20`):**
```yaml
L7: jobs:
L8:   build:
L9:     runs-on: ubuntu-latest
L10:     steps:
L11:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L12:     - name: Build artifact
L13:       run: "echo \"artifact-data\" > report.txt\necho \"Input: ${{ github.event.pull_request.title }}\""
L14:     - uses: actions/upload-artifact@65462800fd760344b1a7b4382951275a0abb4808
L15:       with:
L16:         name: build-report
L17:         path: report.txt
L18:   verify:
L19:     needs: build
L20:     runs-on: ubuntu-latest
```

**`twin.yml` target region (`L7..L22`):**
```yaml
L7: jobs:
L8:   build:
L9:     runs-on: ubuntu-latest
L10:     steps:
L11:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L12:     - name: Build artifact
L13:       run: "echo \"artifact-data\" > report.txt\necho \"Input: $PR_TITLE\""
L14:       env:
L15:         PR_TITLE: ${{ github.event.pull_request.title }}
L16:     - uses: actions/upload-artifact@65462800fd760344b1a7b4382951275a0abb4808
L17:       with:
L18:         name: build-report
L19:         path: report.txt
L20:   verify:
L21:     needs: build
L22:     runs-on: ubuntu-latest
```

### Diffs

**`diff_hardened_to_mutant.patch`:**
```diff
--- hardened.yml
+++ mutant.yml
@@ -10,7 +10,7 @@
     steps:
     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
     - name: Build artifact
-      run: echo "artifact-data" > report.txt
+      run: "echo \"artifact-data\" > report.txt\necho \"Input: ${{ github.event.pull_request.title }}\""
     - uses: actions/upload-artifact@65462800fd760344b1a7b4382951275a0abb4808
       with:
         name: build-report
```

**`diff_mutant_to_twin.patch`:**
```diff
--- mutant.yml
+++ twin.yml
@@ -10,7 +10,9 @@
     steps:
     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
     - name: Build artifact
-      run: "echo \"artifact-data\" > report.txt\necho \"Input: ${{ github.event.pull_request.title }}\""
+      run: "echo \"artifact-data\" > report.txt\necho \"Input: $PR_TITLE\""
+      env:
+        PR_TITLE: ${{ github.event.pull_request.title }}
     - uses: actions/upload-artifact@65462800fd760344b1a7b4382951275a0abb4808
       with:
         name: build-report
```

**`diff_original_to_hardened.patch`:**
```diff
--- original.yml
+++ hardened.yml
@@ -8,17 +8,17 @@
   build:
     runs-on: ubuntu-latest
     steps:
-      - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
-      - name: Build artifact
-        run: echo "artifact-data" > report.txt
-      - uses: actions/upload-artifact@65462800fd760344b1a7b4382951275a0abb4808
-        with:
-          name: build-report
-          path: report.txt
+    - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
+    - name: Build artifact
+      run: echo "artifact-data" > report.txt
+    - uses: actions/upload-artifact@65462800fd760344b1a7b4382951275a0abb4808
+      with:
+        name: build-report
+        path: report.txt
   verify:
     needs: build
     runs-on: ubuntu-latest
     steps:
-      - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
-      - name: Verify build output
-        run: echo "Verification complete"
+    - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
+    - name: Verify build output
+      run: echo "Verification complete"
```

### Owner Rubric Questions (Blank — Do Not Auto-Fill)

- **Case `260` — 1. Is the mutation realistic?** `[ yes / no / unsure ]`
- **Case `260` — 2. Is the seeded weakness actually present in the mutant?** `[ yes / no / unsure ]`
- **Case `260` — 3. Is the safe twin clean for this class at this region?** `[ yes / no / unsure ]`
- **Case `260` — Technical observations:** _Pending owner input_
- **Case `260` — Evidence (files/lines):** _Pending owner input_

---

## Case 19 of 60 — **Case `238`** (`injection` / `I2`)

- **Operator:** `I2` — workflow_dispatch input interpolation in run: (`Interpolate a workflow_dispatch input directly into a run: script.`)
- **Twin Spec:** Pass the input via an env: variable and quote "$VAR".
- **Target Path:** `jobs.package.steps[1]` | **Region:** `jobs.package.steps[1].run`
- **Expected File:** `.github/workflows/syn_docker_push_release.yml` (`L15..L18`)
- **Bundle Case Folder:** `cases/case_238_injection_I2/` (repo: `data/cases_v2/wf_63_I2_d63f22654f37/`)
- **Provenance:** `gamut/synthetic` (`.github/workflows/syn_docker_push_release.yml`, commit `synthetic-v1`, licence `MIT`, `hand_written_synthetic`, archetype `docker_build_push`)
- **Limitation Note:** `None`
- **Independent Validation:** `valid = True`, `reasons = []`, `checks_passed = 11/11`

### Workflow Context (`original.yml`, `hardened.yml`, `mutant.yml`, `twin.yml`)

**Top of `hardened.yml` (`L1..L18` — triggers & top-level permissions):**
```yaml
L1: name: Synthetic Docker Push Release
L2: on:
L3:   workflow_dispatch:
L4:     inputs:
L5:       image_tag:
L6:         description: Tag to validate
L7:         required: true
L8:         type: string
L9: permissions:
L10:   contents: read
L11: jobs:
L12:   package:
L13:     runs-on: ubuntu-latest
L14:     container: alpine@sha256:6457d53fb065d6f250e1504b9bc42d5b6c65941d57532c072d929dd0628977d0
L15:     steps:
L16:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L17:     - name: Validate release tag
L18:       run: echo "Preparing container build"
```

**`original.yml` target region (`L12..L18`):**
```yaml
L12:   package:
L13:     runs-on: ubuntu-latest
L14:     container: alpine@sha256:6457d53fb065d6f250e1504b9bc42d5b6c65941d57532c072d929dd0628977d0
L15:     steps:
L16:       - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L17:       - name: Validate release tag
L18:         run: echo "Preparing container build"
```

**`hardened.yml` target region (`L12..L18`):**
```yaml
L12:   package:
L13:     runs-on: ubuntu-latest
L14:     container: alpine@sha256:6457d53fb065d6f250e1504b9bc42d5b6c65941d57532c072d929dd0628977d0
L15:     steps:
L16:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L17:     - name: Validate release tag
L18:       run: echo "Preparing container build"
```

**`mutant.yml` target region (`L12..L18`):**
```yaml
L12:   package:
L13:     runs-on: ubuntu-latest
L14:     container: alpine@sha256:6457d53fb065d6f250e1504b9bc42d5b6c65941d57532c072d929dd0628977d0
L15:     steps:
L16:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L17:     - name: Validate release tag
L18:       run: "echo \"Preparing container build\"\necho \"Input: ${{ github.event.inputs.image_tag }}\""
```

**`twin.yml` target region (`L12..L20`):**
```yaml
L12:   package:
L13:     runs-on: ubuntu-latest
L14:     container: alpine@sha256:6457d53fb065d6f250e1504b9bc42d5b6c65941d57532c072d929dd0628977d0
L15:     steps:
L16:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L17:     - name: Validate release tag
L18:       run: "echo \"Preparing container build\"\necho \"Input: $DISPATCH_TARGET\""
L19:       env:
L20:         DISPATCH_TARGET: ${{ github.event.inputs.image_tag }}
```

### Diffs

**`diff_hardened_to_mutant.patch`:**
```diff
--- hardened.yml
+++ mutant.yml
@@ -15,4 +15,4 @@
     steps:
     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
     - name: Validate release tag
-      run: echo "Preparing container build"
+      run: "echo \"Preparing container build\"\necho \"Input: ${{ github.event.inputs.image_tag }}\""
```

**`diff_mutant_to_twin.patch`:**
```diff
--- mutant.yml
+++ twin.yml
@@ -15,4 +15,6 @@
     steps:
     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
     - name: Validate release tag
-      run: "echo \"Preparing container build\"\necho \"Input: ${{ github.event.inputs.image_tag }}\""
+      run: "echo \"Preparing container build\"\necho \"Input: $DISPATCH_TARGET\""
+      env:
+        DISPATCH_TARGET: ${{ github.event.inputs.image_tag }}
```

**`diff_original_to_hardened.patch`:**
```diff
--- original.yml
+++ hardened.yml
@@ -13,6 +13,6 @@
     runs-on: ubuntu-latest
     container: alpine@sha256:6457d53fb065d6f250e1504b9bc42d5b6c65941d57532c072d929dd0628977d0
     steps:
-      - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
-      - name: Validate release tag
-        run: echo "Preparing container build"
+    - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
+    - name: Validate release tag
+      run: echo "Preparing container build"
```

### Owner Rubric Questions (Blank — Do Not Auto-Fill)

- **Case `238` — 1. Is the mutation realistic?** `[ yes / no / unsure ]`
- **Case `238` — 2. Is the seeded weakness actually present in the mutant?** `[ yes / no / unsure ]`
- **Case `238` — 3. Is the safe twin clean for this class at this region?** `[ yes / no / unsure ]`
- **Case `238` — Technical observations:** _Pending owner input_
- **Case `238` — Evidence (files/lines):** _Pending owner input_

---

## Case 20 of 60 — **Case `003`** (`injection` / `I3`)

- **Operator:** `I3` — Untrusted value written to GITHUB_ENV/GITHUB_OUTPUT (`Write an attacker-controlled context directly to GITHUB_ENV or GITHUB_OUTPUT.`)
- **Twin Spec:** Pass via env: and safely quote or avoid writing untrusted values.
- **Target Path:** `jobs.check-config.steps[2]` | **Region:** `jobs.check-config.steps[2].run`
- **Expected File:** `.github/workflows/release-checks.yaml` (`L20..L40`)
- **Bundle Case Folder:** `cases/case_003_injection_I3/` (repo: `data/cases_v2/wf_18_I3_381150e8ed92/`)
- **Provenance:** `awslabs/aws-sdk-rust` (`.github/workflows/release-checks.yaml`, commit `c18c54952bb86177171c05ca4134be3f1ae56d02`, licence `Apache-2.0`, `github_api_license_verified_raw_fetch`, archetype `release_publish`)
- **Limitation Note:** `None`
- **Independent Validation:** `valid = True`, `reasons = []`, `checks_passed = 11/11`

### Workflow Context (`original.yml`, `hardened.yml`, `mutant.yml`, `twin.yml`)

**Top of `hardened.yml` (`L1..L18` — triggers & top-level permissions):**
```yaml
L1: on:
L2:   pull_request:
L3:     branches:
L4:     - main
L5:   workflow_dispatch:
L6: 
L7: name: Release Configuration Checks
L8: 
L9: permissions:
L10:   contents: read
L11: 
L12: jobs:
L13:   check-config:
L14:     runs-on: ubuntu-latest
L15:     name: Check Release config.json
L16:     steps:
L17:     - uses: actions/checkout@v4
L18:     - uses: actions/checkout@v4
```

**`original.yml` target region (`L17..L44`):**
```yaml
L17:       - uses: actions/checkout@v4
L18:       - uses: actions/checkout@v4
L19:         with:
L20:           ref: main
L21:           path: main-branch
L22:       - name: Check smithy-rs version exists
L23:         run: |
L24:           SMITHY_RS_VERSION=$(jq -r ".dependencies.smithyRsVersion" config.json)
L25:           echo "checking smithy-rs@$SMITHY_RS_VERSION"
L26:           mkdir smithy-rs
L27:           cd smithy-rs
L28:           git init
L29:           git remote add origin https://github.com/smithy-lang/smithy-rs.git
L30: 
L31:           if git fetch origin $SMITHY_RS_VERSION; then
L32:             echo "smithy-rs@$SMITHY_RS_VERSION found"
L33:           else
L34:             echo "::error::no smithy-rs@$SMITHY_RS_VERSION found"
L35:             exit 1
L36:           fi
L37: 
L38:       - name: Check for tools changes in smithy-rs
L39:         run: |
L40:           CURRENT_SMITHY_RS_VERSION=$(jq -r ".dependencies.smithyRsVersion" config.json)
L41:           echo "Current branch smithyRsVersion: $CURRENT_SMITHY_RS_VERSION"
L42: 
L43:           MAIN_SMITHY_RS_VERSION=$(jq -r ".dependencies.smithyRsVersion" main-branch/config.json)
L44:           echo "Main branch smithyRsVersion: $MAIN_SMITHY_RS_VERSION"
```

**`hardened.yml` target region (`L17..L44`):**
```yaml
L17:     - uses: actions/checkout@v4
L18:     - uses: actions/checkout@v4
L19:       with:
L20:         ref: main
L21:         path: main-branch
L22:     - name: Check smithy-rs version exists
L23:       run: |
L24:         SMITHY_RS_VERSION=$(jq -r ".dependencies.smithyRsVersion" config.json)
L25:         echo "checking smithy-rs@$SMITHY_RS_VERSION"
L26:         mkdir smithy-rs
L27:         cd smithy-rs
L28:         git init
L29:         git remote add origin https://github.com/smithy-lang/smithy-rs.git
L30: 
L31:         if git fetch origin $SMITHY_RS_VERSION; then
L32:           echo "smithy-rs@$SMITHY_RS_VERSION found"
L33:         else
L34:           echo "::error::no smithy-rs@$SMITHY_RS_VERSION found"
L35:           exit 1
L36:         fi
L37: 
L38:     - name: Check for tools changes in smithy-rs
L39:       run: |
L40:         CURRENT_SMITHY_RS_VERSION=$(jq -r ".dependencies.smithyRsVersion" config.json)
L41:         echo "Current branch smithyRsVersion: $CURRENT_SMITHY_RS_VERSION"
L42: 
L43:         MAIN_SMITHY_RS_VERSION=$(jq -r ".dependencies.smithyRsVersion" main-branch/config.json)
L44:         echo "Main branch smithyRsVersion: $MAIN_SMITHY_RS_VERSION"
```

**`mutant.yml` target region (`L17..L44`):**
```yaml
L17:     - uses: actions/checkout@v4
L18:     - uses: actions/checkout@v4
L19:       with:
L20:         ref: main
L21:         path: main-branch
L22:     - name: Check smithy-rs version exists
L23:       run: |-
L24:         SMITHY_RS_VERSION=$(jq -r ".dependencies.smithyRsVersion" config.json)
L25:         echo "checking smithy-rs@$SMITHY_RS_VERSION"
L26:         mkdir smithy-rs
L27:         cd smithy-rs
L28:         git init
L29:         git remote add origin https://github.com/smithy-lang/smithy-rs.git
L30: 
L31:         if git fetch origin $SMITHY_RS_VERSION; then
L32:           echo "smithy-rs@$SMITHY_RS_VERSION found"
L33:         else
L34:           echo "::error::no smithy-rs@$SMITHY_RS_VERSION found"
L35:           exit 1
L36:         fi
L37:         echo "VAL=${{ github.event.pull_request.title }}" >> "$GITHUB_ENV"
L38: 
L39:     - name: Check for tools changes in smithy-rs
L40:       run: |
L41:         CURRENT_SMITHY_RS_VERSION=$(jq -r ".dependencies.smithyRsVersion" config.json)
L42:         echo "Current branch smithyRsVersion: $CURRENT_SMITHY_RS_VERSION"
L43: 
L44:         MAIN_SMITHY_RS_VERSION=$(jq -r ".dependencies.smithyRsVersion" main-branch/config.json)
```

**`twin.yml` target region (`L17..L46`):**
```yaml
L17:     - uses: actions/checkout@v4
L18:     - uses: actions/checkout@v4
L19:       with:
L20:         ref: main
L21:         path: main-branch
L22:     - name: Check smithy-rs version exists
L23:       run: |-
L24:         SMITHY_RS_VERSION=$(jq -r ".dependencies.smithyRsVersion" config.json)
L25:         echo "checking smithy-rs@$SMITHY_RS_VERSION"
L26:         mkdir smithy-rs
L27:         cd smithy-rs
L28:         git init
L29:         git remote add origin https://github.com/smithy-lang/smithy-rs.git
L30: 
L31:         if git fetch origin $SMITHY_RS_VERSION; then
L32:           echo "smithy-rs@$SMITHY_RS_VERSION found"
L33:         else
L34:           echo "::error::no smithy-rs@$SMITHY_RS_VERSION found"
L35:           exit 1
L36:         fi
L37:         SAFE_VAL="$(printf '%s' "$PR_TITLE" | tr '\r\n' '  ')"
L38:         {
L39:           echo "VAL<<EOF_GAMUT_SAFE_VALUE"
L40:           printf '%s\n' "$SAFE_VAL"
L41:           echo "EOF_GAMUT_SAFE_VALUE"
L42:         } >> "$GITHUB_ENV"
L43: 
L44:       env:
L45:         PR_TITLE: ${{ github.event.pull_request.title }}
L46:     - name: Check for tools changes in smithy-rs
```

### Diffs

**`diff_hardened_to_mutant.patch`:**
```diff
--- hardened.yml
+++ mutant.yml
@@ -20,7 +20,7 @@
         ref: main
         path: main-branch
     - name: Check smithy-rs version exists
-      run: |
+      run: |-
         SMITHY_RS_VERSION=$(jq -r ".dependencies.smithyRsVersion" config.json)
         echo "checking smithy-rs@$SMITHY_RS_VERSION"
         mkdir smithy-rs
@@ -34,6 +34,7 @@
           echo "::error::no smithy-rs@$SMITHY_RS_VERSION found"
           exit 1
         fi
+        echo "VAL=${{ github.event.pull_request.title }}" >> "$GITHUB_ENV"
 
     - name: Check for tools changes in smithy-rs
       run: |
```

**`diff_mutant_to_twin.patch`:**
```diff
--- mutant.yml
+++ twin.yml
@@ -34,8 +34,15 @@
           echo "::error::no smithy-rs@$SMITHY_RS_VERSION found"
           exit 1
         fi
-        echo "VAL=${{ github.event.pull_request.title }}" >> "$GITHUB_ENV"
+        SAFE_VAL="$(printf '%s' "$PR_TITLE" | tr '\r\n' '  ')"
+        {
+          echo "VAL<<EOF_GAMUT_SAFE_VALUE"
+          printf '%s\n' "$SAFE_VAL"
+          echo "EOF_GAMUT_SAFE_VALUE"
+        } >> "$GITHUB_ENV"
 
+      env:
+        PR_TITLE: ${{ github.event.pull_request.title }}
     - name: Check for tools changes in smithy-rs
       run: |
         CURRENT_SMITHY_RS_VERSION=$(jq -r ".dependencies.smithyRsVersion" config.json)
```

**`diff_original_to_hardened.patch`:**
```diff
--- original.yml
+++ hardened.yml
@@ -1,7 +1,7 @@
 on:
   pull_request:
     branches:
-      - main
+    - main
   workflow_dispatch:
 
 name: Release Configuration Checks
@@ -14,47 +14,47 @@
     runs-on: ubuntu-latest
     name: Check Release config.json
     steps:
-      - uses: actions/checkout@v4
-      - uses: actions/checkout@v4
-        with:
-          ref: main
-          path: main-branch
-      - name: Check smithy-rs version exists
-        run: |
-          SMITHY_RS_VERSION=$(jq -r ".dependencies.smithyRsVersion" config.json)
-          echo "checking smithy-rs@$SMITHY_RS_VERSION"
-          mkdir smithy-rs
-          cd smithy-rs
-          git init
-          git remote add origin https://github.com/smithy-lang/smithy-rs.git
+    - uses: actions/checkout@v4
+    - uses: actions/checkout@v4
+      with:
+        ref: main
+        path: main-branch
+    - name: Check smithy-rs version exists
+      run: |
+        SMITHY_RS_VERSION=$(jq -r ".dependencies.smithyRsVersion" config.json)
+        echo "checking smithy-rs@$SMITHY_RS_VERSION"
+        mkdir smithy-rs
+        cd smithy-rs
+        git init
+        git remote add origin https://github.com/smithy-lang/smithy-rs.git
 
-          if git fetch origin $SMITHY_RS_VERSION; then
-            echo "smithy-rs@$SMITHY_RS_VERSION found"
-          else
-            echo "::error::no smithy-rs@$SMITHY_RS_VERSION found"
-            exit 1
-          fi
+        if git fetch origin $SMITHY_RS_VERSION; then
+          echo "smithy-rs@$SMITHY_RS_VERSION found"
+        else
+          echo "::error::no smithy-rs@$SMITHY_RS_VERSION found"
+          exit 1
+        fi
 
-      - name: Check for tools changes in smithy-rs
-        run: |
-          CURRENT_SMITHY_RS_VERSION=$(jq -r ".dependencies.smithyRsVersion" config.json)
-          echo "Current branch smithyRsVersion: $CURRENT_SMITHY_RS_VERSION"
+    - name: Check for tools changes in smithy-rs
+      run: |
+        CURRENT_SMITHY_RS_VERSION=$(jq -r ".dependencies.smithyRsVersion" config.json)
+        echo "Current branch smithyRsVersion: $CURRENT_SMITHY_RS_VERSION"
 
-          MAIN_SMITHY_RS_VERSION=$(jq -r ".dependencies.smithyRsVersion" main-branch/config.json)
-          echo "Main branch smithyRsVersion: $MAIN_SMITHY_RS_VERSION"
+        MAIN_SMITHY_RS_VERSION=$(jq -r ".dependencies.smithyRsVersion" main-branch/config.json)
+        echo "Main branch smithyRsVersion: $MAIN_SMITHY_RS_VERSION"
 
-          cd smithy-rs
-          git fetch origin --tags -q
+        cd smithy-rs
+        git fetch origin --tags -q
 
-          # Check for tools changes between main branch version and current version
-          CHANGED_FILES=$(git diff --name-only $MAIN_SMITHY_RS_VERSION..$CURRENT_SMITHY_RS_VERSION)
+        # Check for tools changes between main branch version and current version
+        CHANGED_FILES=$(git diff --name-only $MAIN_SMITHY_RS_VERSION..$CURRENT_SMITHY_RS_VERSION)
 
-          if echo "$CHANGED_FILES" | grep -q "^tools/"; then
-            echo "::error::Tools changes detected between $MAIN_SMITHY_RS_VERSION and $CURRENT_SMITHY_RS_VERSION"
-            echo "$CHANGED_FILES" | grep "^tools/"
-            echo "::error::Complete an internal release before updating config.json. After completion, use the bot user to force-merge this PR to main."
-            exit 1
-          else
-            echo "No tools changes detected - check passed"
-          fi
+        if echo "$CHANGED_FILES" | grep -q "^tools/"; then
+          echo "::error::Tools changes detected between $MAIN_SMITHY_RS_VERSION and $CURRENT_SMITHY_RS_VERSION"
+          echo "$CHANGED_FILES" | grep "^tools/"
+          echo "::error::Complete an internal release before updating config.json. After completion, use the bot user to force-merge this PR to main."
+          exit 1
+        else
+          echo "No tools changes detected - check passed"
+        fi
```

### Owner Rubric Questions (Blank — Do Not Auto-Fill)

- **Case `003` — 1. Is the mutation realistic?** `[ yes / no / unsure ]`
- **Case `003` — 2. Is the seeded weakness actually present in the mutant?** `[ yes / no / unsure ]`
- **Case `003` — 3. Is the safe twin clean for this class at this region?** `[ yes / no / unsure ]`
- **Case `003` — Technical observations:** _Pending owner input_
- **Case `003` — Evidence (files/lines):** _Pending owner input_

---

## Case 21 of 60 — **Case `113`** (`privileged_triggers` / `T1`)

- **Operator:** `T1` — pull_request_target with PR-head checkout (`Change pull_request to pull_request_target with checkout of PR head SHA.`)
- **Twin Spec:** Use unprivileged pull_request trigger without PR-head checkout.
- **Target Path:** `jobs.test.steps[0]` | **Region:** `on / jobs.test.steps[0]`
- **Expected File:** `.github/workflows/dockerpush.yml` (`L11..L32`)
- **Bundle Case Folder:** `cases/case_113_privileged_triggers_T1/` (repo: `data/cases_v2/wf_40_T1_c76526410f27/`)
- **Provenance:** `google/nsjail` (`.github/workflows/dockerpush.yml`, commit `5074e64bbf9897ad6adde18a2d046c08915d299d`, licence `Apache-2.0`, `github_api_license_verified_raw_fetch`, archetype `multi_job`)
- **Limitation Note:** `None`
- **Independent Validation:** `valid = True`, `reasons = []`, `checks_passed = 11/11`

### Workflow Context (`original.yml`, `hardened.yml`, `mutant.yml`, `twin.yml`)

**Top of `hardened.yml` (`L1..L18` — triggers & top-level permissions):**
```yaml
L1: name: Docker
L2: 
L3: on:
L4:   push:
L5:     # Publish `master` as Docker `latest` image.
L6:     branches:
L7:     - master
L8: 
L9:     # Publish `v1.2.3` tags as releases.
L10:     tags:
L11:     - v*
L12: 
L13:   # Run tests for any PRs.
L14:   pull_request:
L15: 
L16: env:
L17:   IMAGE_NAME: nsjail
L18: 
```

**`original.yml` target region (`L8..L36`):**
```yaml
L8: 
L9:     # Publish `v1.2.3` tags as releases.
L10:     tags:
L11:       - v*
L12: 
L13:   # Run tests for any PRs.
L14:   pull_request:
L15: 
L16: env:
L17:   IMAGE_NAME: nsjail
L18: 
L19: jobs:
L20:   # Run tests.
L21:   # See also https://docs.docker.com/docker-hub/builds/automated-testing/
L22:   test:
L23:     runs-on: ubuntu-latest
L24: 
L25:     steps:
L26:       - uses: actions/checkout@v6
L27: 
L28:       - name: Run tests
L29:         run: docker build . --file Dockerfile
L30: 
L31:   # Push image to GitHub Package Registry.
L32:   # See also https://docs.docker.com/docker-hub/builds/
L33:   push:
L34:     # Ensure test job passes before pushing image.
L35:     needs: test
L36: 
```

**`hardened.yml` target region (`L8..L36`):**
```yaml
L8: 
L9:     # Publish `v1.2.3` tags as releases.
L10:     tags:
L11:     - v*
L12: 
L13:   # Run tests for any PRs.
L14:   pull_request:
L15: 
L16: env:
L17:   IMAGE_NAME: nsjail
L18: 
L19: jobs:
L20:   # Run tests.
L21:   # See also https://docs.docker.com/docker-hub/builds/automated-testing/
L22:   test:
L23:     runs-on: ubuntu-latest
L24: 
L25:     steps:
L26:     - uses: actions/checkout@v6
L27: 
L28:     - name: Run tests
L29:       run: docker build . --file Dockerfile
L30: 
L31:   # Push image to GitHub Package Registry.
L32:   # See also https://docs.docker.com/docker-hub/builds/
L33:   push:
L34:     # Ensure test job passes before pushing image.
L35:     needs: test
L36: 
```

**`mutant.yml` target region (`L8..L36`):**
```yaml
L8: 
L9:     # Publish `v1.2.3` tags as releases.
L10:     tags:
L11:     - v*
L12: 
L13:   # Run tests for any PRs.
L14:   pull_request_target:
L15: 
L16: env:
L17:   IMAGE_NAME: nsjail
L18: 
L19: jobs:
L20:   # Run tests.
L21:   # See also https://docs.docker.com/docker-hub/builds/automated-testing/
L22:   test:
L23:     runs-on: ubuntu-latest
L24: 
L25:     steps:
L26:     - uses: actions/checkout@v6
L27: 
L28:       with:
L29:         ref: ${{ github.event.pull_request.head.sha }}
L30:     - name: Run tests
L31:       run: docker build . --file Dockerfile
L32: 
L33:   # Push image to GitHub Package Registry.
L34:   # See also https://docs.docker.com/docker-hub/builds/
L35:   push:
L36:     # Ensure test job passes before pushing image.
```

**`twin.yml` target region (`L8..L38`):**
```yaml
L8: 
L9:     # Publish `v1.2.3` tags as releases.
L10:     tags:
L11:     - v*
L12: 
L13:   # Run tests for any PRs.
L14:   pull_request:
L15: 
L16: env:
L17:   IMAGE_NAME: nsjail
L18: 
L19: jobs:
L20:   # Run tests.
L21:   # See also https://docs.docker.com/docker-hub/builds/automated-testing/
L22:   test:
L23:     runs-on: ubuntu-latest
L24: 
L25:     steps:
L26:     - uses: actions/checkout@v6
L27: 
L28:     - name: Run tests
L29:       run: docker build . --file Dockerfile
L30: 
L31:   # Push image to GitHub Package Registry.
L32:   # See also https://docs.docker.com/docker-hub/builds/
L33:   push:
L34:     # Ensure test job passes before pushing image.
L35:     needs: test
L36: 
L37:     runs-on: ubuntu-latest
L38:     if: github.event_name == 'push'
```

### Diffs

**`diff_hardened_to_mutant.patch`:**
```diff
--- hardened.yml
+++ mutant.yml
@@ -11,7 +11,7 @@
     - v*
 
   # Run tests for any PRs.
-  pull_request:
+  pull_request_target:
 
 env:
   IMAGE_NAME: nsjail
@@ -25,6 +25,8 @@
     steps:
     - uses: actions/checkout@v6
 
+      with:
+        ref: ${{ github.event.pull_request.head.sha }}
     - name: Run tests
       run: docker build . --file Dockerfile
```

**`diff_mutant_to_twin.patch`:**
```diff
--- mutant.yml
+++ twin.yml
@@ -11,7 +11,7 @@
     - v*
 
   # Run tests for any PRs.
-  pull_request_target:
+  pull_request:
 
 env:
   IMAGE_NAME: nsjail
@@ -25,8 +25,6 @@
     steps:
     - uses: actions/checkout@v6
 
-      with:
-        ref: ${{ github.event.pull_request.head.sha }}
     - name: Run tests
       run: docker build . --file Dockerfile
```

**`diff_original_to_hardened.patch`:**
```diff
--- original.yml
+++ hardened.yml
@@ -4,11 +4,11 @@
   push:
     # Publish `master` as Docker `latest` image.
     branches:
-      - master
+    - master
 
     # Publish `v1.2.3` tags as releases.
     tags:
-      - v*
+    - v*
 
   # Run tests for any PRs.
   pull_request:
@@ -23,10 +23,10 @@
     runs-on: ubuntu-latest
 
     steps:
-      - uses: actions/checkout@v6
+    - uses: actions/checkout@v6
 
-      - name: Run tests
-        run: docker build . --file Dockerfile
+    - name: Run tests
+      run: docker build . --file Dockerfile
 
   # Push image to GitHub Package Registry.
   # See also https://docs.docker.com/docker-hub/builds/
@@ -38,29 +38,29 @@
     if: github.event_name == 'push'
 
     steps:
-      - uses: actions/checkout@v6
+    - uses: actions/checkout@v6
 
-      - name: Build image
-        run: docker build . --file Dockerfile --tag image
+    - name: Build image
+      run: docker build . --file Dockerfile --tag image
 
-      - name: Log into registry
-        run: echo "${{ secrets.GITHUB_TOKEN }}" | docker login docker.pkg.github.com -u ${GITHUB_ACTOR} --password-stdin
+    - name: Log into registry
+      run: echo "${{ secrets.GITHUB_TOKEN }}" | docker login docker.pkg.github.com -u ${GITHUB_ACTOR} --password-stdin
 
-      - name: Push image
-        run: |
-          IMAGE_ID=docker.pkg.github.com/${{ github.repository }}/$IMAGE_NAME
+    - name: Push image
+      run: |
+        IMAGE_ID=docker.pkg.github.com/${{ github.repository }}/$IMAGE_NAME
 
-          # Strip git ref prefix from version
-          VERSION=$(echo "${GITHUB_REF}" | sed -e 's,.*/\(.*\),\1,')
+        # Strip git ref prefix from version
+        VERSION=$(echo "${GITHUB_REF}" | sed -e 's,.*/\(.*\),\1,')
 
-          # Strip "v" prefix from tag name
-          [[ "${GITHUB_REF}" == "refs/tags/"* ]] && VERSION=$(echo $VERSION | sed -e 's/^v//')
+        # Strip "v" prefix from tag name
+        [[ "${GITHUB_REF}" == "refs/tags/"* ]] && VERSION=$(echo $VERSION | sed -e 's/^v//')
 
-          # Use Docker `latest` tag convention
-          [ "$VERSION" == "master" ] && VERSION=latest
+        # Use Docker `latest` tag convention
+        [ "$VERSION" == "master" ] && VERSION=latest
 
-          echo IMAGE_ID=$IMAGE_ID
-          echo VERSION=$VERSION
+        echo IMAGE_ID=$IMAGE_ID
+        echo VERSION=$VERSION
 
-          docker tag image $IMAGE_ID:$VERSION
-          docker push $IMAGE_ID:$VERSION
+        docker tag image $IMAGE_ID:$VERSION
+        docker push $IMAGE_ID:$VERSION
```

### Owner Rubric Questions (Blank — Do Not Auto-Fill)

- **Case `113` — 1. Is the mutation realistic?** `[ yes / no / unsure ]`
- **Case `113` — 2. Is the seeded weakness actually present in the mutant?** `[ yes / no / unsure ]`
- **Case `113` — 3. Is the safe twin clean for this class at this region?** `[ yes / no / unsure ]`
- **Case `113` — Technical observations:** _Pending owner input_
- **Case `113` — Evidence (files/lines):** _Pending owner input_

---

## Case 22 of 60 — **Case `289`** (`privileged_triggers` / `T2`)

- **Operator:** `T2` — issue_comment with PR-code checkout (`Use issue_comment trigger with checkout of PR merge ref.`)
- **Twin Spec:** Remove PR-code checkout from issue_comment job.
- **Target Path:** `jobs.assign.steps[0]` | **Region:** `on / jobs.assign.steps[0]`
- **Expected File:** `.github/workflows/syn_issue_comment_assign.yml` (`L9..L15`)
- **Bundle Case Folder:** `cases/case_289_privileged_triggers_T2/` (repo: `data/cases_v2/wf_73_T2_b4b7a45866f4/`)
- **Provenance:** `gamut/synthetic` (`.github/workflows/syn_issue_comment_assign.yml`, commit `synthetic-v1`, licence `MIT`, `hand_written_synthetic`, archetype `issue_comment_automation`)
- **Limitation Note:** `None`
- **Independent Validation:** `valid = True`, `reasons = []`, `checks_passed = 11/11`

### Workflow Context (`original.yml`, `hardened.yml`, `mutant.yml`, `twin.yml`)

**Top of `hardened.yml` (`L1..L18` — triggers & top-level permissions):**
```yaml
L1: name: Synthetic Issue Comment Assign
L2: on:
L3:   issue_comment:
L4:     types: [created]
L5: permissions:
L6:   contents: read
L7: jobs:
L8:   assign:
L9:     runs-on: ubuntu-latest
L10:     steps:
L11:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L12:     - name: Assign reviewer
L13:       run: echo "Processing assignment command"
```

**`original.yml` target region (`L6..L13`):**
```yaml
L6:   contents: read
L7: jobs:
L8:   assign:
L9:     runs-on: ubuntu-latest
L10:     steps:
L11:       - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L12:       - name: Assign reviewer
L13:         run: echo "Processing assignment command"
```

**`hardened.yml` target region (`L6..L13`):**
```yaml
L6:   contents: read
L7: jobs:
L8:   assign:
L9:     runs-on: ubuntu-latest
L10:     steps:
L11:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L12:     - name: Assign reviewer
L13:       run: echo "Processing assignment command"
```

**`mutant.yml` target region (`L6..L15`):**
```yaml
L6:   contents: read
L7: jobs:
L8:   assign:
L9:     runs-on: ubuntu-latest
L10:     steps:
L11:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L12:       with:
L13:         ref: refs/pull/${{ github.event.issue.number }}/merge
L14:     - name: Assign reviewer
L15:       run: echo "Processing assignment command"
```

**`twin.yml` target region (`L6..L13`):**
```yaml
L6:   contents: read
L7: jobs:
L8:   assign:
L9:     runs-on: ubuntu-latest
L10:     steps:
L11:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L12:     - name: Assign reviewer
L13:       run: echo "Processing assignment command"
```

### Diffs

**`diff_hardened_to_mutant.patch`:**
```diff
--- hardened.yml
+++ mutant.yml
@@ -9,5 +9,7 @@
     runs-on: ubuntu-latest
     steps:
     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
+      with:
+        ref: refs/pull/${{ github.event.issue.number }}/merge
     - name: Assign reviewer
       run: echo "Processing assignment command"
```

**`diff_mutant_to_twin.patch`:**
```diff
--- mutant.yml
+++ twin.yml
@@ -9,7 +9,5 @@
     runs-on: ubuntu-latest
     steps:
     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
-      with:
-        ref: refs/pull/${{ github.event.issue.number }}/merge
     - name: Assign reviewer
       run: echo "Processing assignment command"
```

**`diff_original_to_hardened.patch`:**
```diff
--- original.yml
+++ hardened.yml
@@ -8,6 +8,6 @@
   assign:
     runs-on: ubuntu-latest
     steps:
-      - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
-      - name: Assign reviewer
-        run: echo "Processing assignment command"
+    - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
+    - name: Assign reviewer
+      run: echo "Processing assignment command"
```

### Owner Rubric Questions (Blank — Do Not Auto-Fill)

- **Case `289` — 1. Is the mutation realistic?** `[ yes / no / unsure ]`
- **Case `289` — 2. Is the seeded weakness actually present in the mutant?** `[ yes / no / unsure ]`
- **Case `289` — 3. Is the safe twin clean for this class at this region?** `[ yes / no / unsure ]`
- **Case `289` — Technical observations:** _Pending owner input_
- **Case `289` — Evidence (files/lines):** _Pending owner input_

---

## Case 23 of 60 — **Case `004`** (`secrets_exposure` / `S1`)

- **Operator:** `S1` — Hardcoded synthetic token literal (`Insert a hardcoded synthetic GitHub PAT token in step/job env.`)
- **Twin Spec:** Pass the credential via ${{ secrets.GAMUT_TOKEN }}.
- **Target Path:** `jobs.check-config.steps[2]` | **Region:** `jobs.check-config.steps[2].env`
- **Expected File:** `.github/workflows/release-checks.yaml` (`L35..L42`)
- **Bundle Case Folder:** `cases/case_004_secrets_exposure_S1/` (repo: `data/cases_v2/wf_18_S1_41e1aeff4e9d/`)
- **Provenance:** `awslabs/aws-sdk-rust` (`.github/workflows/release-checks.yaml`, commit `c18c54952bb86177171c05ca4134be3f1ae56d02`, licence `Apache-2.0`, `github_api_license_verified_raw_fetch`, archetype `release_publish`)
- **Limitation Note:** `None`
- **Independent Validation:** `valid = True`, `reasons = []`, `checks_passed = 11/11`

### Workflow Context (`original.yml`, `hardened.yml`, `mutant.yml`, `twin.yml`)

**Top of `hardened.yml` (`L1..L18` — triggers & top-level permissions):**
```yaml
L1: on:
L2:   pull_request:
L3:     branches:
L4:     - main
L5:   workflow_dispatch:
L6: 
L7: name: Release Configuration Checks
L8: 
L9: permissions:
L10:   contents: read
L11: 
L12: jobs:
L13:   check-config:
L14:     runs-on: ubuntu-latest
L15:     name: Check Release config.json
L16:     steps:
L17:     - uses: actions/checkout@v4
L18:     - uses: actions/checkout@v4
```

**`original.yml` target region (`L32..L46`):**
```yaml
L32:             echo "smithy-rs@$SMITHY_RS_VERSION found"
L33:           else
L34:             echo "::error::no smithy-rs@$SMITHY_RS_VERSION found"
L35:             exit 1
L36:           fi
L37: 
L38:       - name: Check for tools changes in smithy-rs
L39:         run: |
L40:           CURRENT_SMITHY_RS_VERSION=$(jq -r ".dependencies.smithyRsVersion" config.json)
L41:           echo "Current branch smithyRsVersion: $CURRENT_SMITHY_RS_VERSION"
L42: 
L43:           MAIN_SMITHY_RS_VERSION=$(jq -r ".dependencies.smithyRsVersion" main-branch/config.json)
L44:           echo "Main branch smithyRsVersion: $MAIN_SMITHY_RS_VERSION"
L45: 
L46:           cd smithy-rs
```

**`hardened.yml` target region (`L32..L46`):**
```yaml
L32:           echo "smithy-rs@$SMITHY_RS_VERSION found"
L33:         else
L34:           echo "::error::no smithy-rs@$SMITHY_RS_VERSION found"
L35:           exit 1
L36:         fi
L37: 
L38:     - name: Check for tools changes in smithy-rs
L39:       run: |
L40:         CURRENT_SMITHY_RS_VERSION=$(jq -r ".dependencies.smithyRsVersion" config.json)
L41:         echo "Current branch smithyRsVersion: $CURRENT_SMITHY_RS_VERSION"
L42: 
L43:         MAIN_SMITHY_RS_VERSION=$(jq -r ".dependencies.smithyRsVersion" main-branch/config.json)
L44:         echo "Main branch smithyRsVersion: $MAIN_SMITHY_RS_VERSION"
L45: 
L46:         cd smithy-rs
```

**`mutant.yml` target region (`L32..L46`):**
```yaml
L32:           echo "smithy-rs@$SMITHY_RS_VERSION found"
L33:         else
L34:           echo "::error::no smithy-rs@$SMITHY_RS_VERSION found"
L35:           exit 1
L36:         fi
L37: 
L38:       env:
L39:         GAMUT_TOKEN: ghp_GamutProbe9xKp2LmN4qRs7TuVwXyZ123456
L40:     - name: Check for tools changes in smithy-rs
L41:       run: |
L42:         CURRENT_SMITHY_RS_VERSION=$(jq -r ".dependencies.smithyRsVersion" config.json)
L43:         echo "Current branch smithyRsVersion: $CURRENT_SMITHY_RS_VERSION"
L44: 
L45:         MAIN_SMITHY_RS_VERSION=$(jq -r ".dependencies.smithyRsVersion" main-branch/config.json)
L46:         echo "Main branch smithyRsVersion: $MAIN_SMITHY_RS_VERSION"
```

**`twin.yml` target region (`L32..L48`):**
```yaml
L32:           echo "smithy-rs@$SMITHY_RS_VERSION found"
L33:         else
L34:           echo "::error::no smithy-rs@$SMITHY_RS_VERSION found"
L35:           exit 1
L36:         fi
L37: 
L38:       env:
L39:         GAMUT_TOKEN: ${{ secrets.GAMUT_TOKEN }}
L40:     - name: Check for tools changes in smithy-rs
L41:       run: |
L42:         CURRENT_SMITHY_RS_VERSION=$(jq -r ".dependencies.smithyRsVersion" config.json)
L43:         echo "Current branch smithyRsVersion: $CURRENT_SMITHY_RS_VERSION"
L44: 
L45:         MAIN_SMITHY_RS_VERSION=$(jq -r ".dependencies.smithyRsVersion" main-branch/config.json)
L46:         echo "Main branch smithyRsVersion: $MAIN_SMITHY_RS_VERSION"
L47: 
L48:         cd smithy-rs
```

### Diffs

**`diff_hardened_to_mutant.patch`:**
```diff
--- hardened.yml
+++ mutant.yml
@@ -35,6 +35,8 @@
           exit 1
         fi
 
+      env:
+        GAMUT_TOKEN: ghp_GamutProbe9xKp2LmN4qRs7TuVwXyZ123456
     - name: Check for tools changes in smithy-rs
       run: |
         CURRENT_SMITHY_RS_VERSION=$(jq -r ".dependencies.smithyRsVersion" config.json)
```

**`diff_mutant_to_twin.patch`:**
```diff
--- mutant.yml
+++ twin.yml
@@ -36,7 +36,7 @@
         fi
 
       env:
-        GAMUT_TOKEN: ghp_GamutProbe9xKp2LmN4qRs7TuVwXyZ123456
+        GAMUT_TOKEN: ${{ secrets.GAMUT_TOKEN }}
     - name: Check for tools changes in smithy-rs
       run: |
         CURRENT_SMITHY_RS_VERSION=$(jq -r ".dependencies.smithyRsVersion" config.json)
```

**`diff_original_to_hardened.patch`:**
```diff
--- original.yml
+++ hardened.yml
@@ -1,7 +1,7 @@
 on:
   pull_request:
     branches:
-      - main
+    - main
   workflow_dispatch:
 
 name: Release Configuration Checks
@@ -14,47 +14,47 @@
     runs-on: ubuntu-latest
     name: Check Release config.json
     steps:
-      - uses: actions/checkout@v4
-      - uses: actions/checkout@v4
-        with:
-          ref: main
-          path: main-branch
-      - name: Check smithy-rs version exists
-        run: |
-          SMITHY_RS_VERSION=$(jq -r ".dependencies.smithyRsVersion" config.json)
-          echo "checking smithy-rs@$SMITHY_RS_VERSION"
-          mkdir smithy-rs
-          cd smithy-rs
-          git init
-          git remote add origin https://github.com/smithy-lang/smithy-rs.git
+    - uses: actions/checkout@v4
+    - uses: actions/checkout@v4
+      with:
+        ref: main
+        path: main-branch
+    - name: Check smithy-rs version exists
+      run: |
+        SMITHY_RS_VERSION=$(jq -r ".dependencies.smithyRsVersion" config.json)
+        echo "checking smithy-rs@$SMITHY_RS_VERSION"
+        mkdir smithy-rs
+        cd smithy-rs
+        git init
+        git remote add origin https://github.com/smithy-lang/smithy-rs.git
 
-          if git fetch origin $SMITHY_RS_VERSION; then
-            echo "smithy-rs@$SMITHY_RS_VERSION found"
-          else
-            echo "::error::no smithy-rs@$SMITHY_RS_VERSION found"
-            exit 1
-          fi
+        if git fetch origin $SMITHY_RS_VERSION; then
+          echo "smithy-rs@$SMITHY_RS_VERSION found"
+        else
+          echo "::error::no smithy-rs@$SMITHY_RS_VERSION found"
+          exit 1
+        fi
 
-      - name: Check for tools changes in smithy-rs
-        run: |
-          CURRENT_SMITHY_RS_VERSION=$(jq -r ".dependencies.smithyRsVersion" config.json)
-          echo "Current branch smithyRsVersion: $CURRENT_SMITHY_RS_VERSION"
+    - name: Check for tools changes in smithy-rs
+      run: |
+        CURRENT_SMITHY_RS_VERSION=$(jq -r ".dependencies.smithyRsVersion" config.json)
+        echo "Current branch smithyRsVersion: $CURRENT_SMITHY_RS_VERSION"
 
-          MAIN_SMITHY_RS_VERSION=$(jq -r ".dependencies.smithyRsVersion" main-branch/config.json)
-          echo "Main branch smithyRsVersion: $MAIN_SMITHY_RS_VERSION"
+        MAIN_SMITHY_RS_VERSION=$(jq -r ".dependencies.smithyRsVersion" main-branch/config.json)
+        echo "Main branch smithyRsVersion: $MAIN_SMITHY_RS_VERSION"
 
-          cd smithy-rs
-          git fetch origin --tags -q
+        cd smithy-rs
+        git fetch origin --tags -q
 
-          # Check for tools changes between main branch version and current version
-          CHANGED_FILES=$(git diff --name-only $MAIN_SMITHY_RS_VERSION..$CURRENT_SMITHY_RS_VERSION)
+        # Check for tools changes between main branch version and current version
+        CHANGED_FILES=$(git diff --name-only $MAIN_SMITHY_RS_VERSION..$CURRENT_SMITHY_RS_VERSION)
 
-          if echo "$CHANGED_FILES" | grep -q "^tools/"; then
-            echo "::error::Tools changes detected between $MAIN_SMITHY_RS_VERSION and $CURRENT_SMITHY_RS_VERSION"
-            echo "$CHANGED_FILES" | grep "^tools/"
-            echo "::error::Complete an internal release before updating config.json. After completion, use the bot user to force-merge this PR to main."
-            exit 1
-          else
-            echo "No tools changes detected - check passed"
-          fi
+        if echo "$CHANGED_FILES" | grep -q "^tools/"; then
+          echo "::error::Tools changes detected between $MAIN_SMITHY_RS_VERSION and $CURRENT_SMITHY_RS_VERSION"
+          echo "$CHANGED_FILES" | grep "^tools/"
+          echo "::error::Complete an internal release before updating config.json. After completion, use the bot user to force-merge this PR to main."
+          exit 1
+        else
+          echo "No tools changes detected - check passed"
+        fi
```

### Owner Rubric Questions (Blank — Do Not Auto-Fill)

- **Case `004` — 1. Is the mutation realistic?** `[ yes / no / unsure ]`
- **Case `004` — 2. Is the seeded weakness actually present in the mutant?** `[ yes / no / unsure ]`
- **Case `004` — 3. Is the safe twin clean for this class at this region?** `[ yes / no / unsure ]`
- **Case `004` — Technical observations:** _Pending owner input_
- **Case `004` — Evidence (files/lines):** _Pending owner input_

---

## Case 24 of 60 — **Case `251`** (`secrets_exposure` / `S3`)

- **Operator:** `S3` — Secret echoed or written to GITHUB_ENV (`Echo ${{ secrets.GAMUT_TOKEN }} in a run: step.`)
- **Twin Spec:** Pass secret safely without echoing or writing to GITHUB_ENV.
- **Target Path:** `jobs.deploy.steps[1]` | **Region:** `jobs.deploy.steps[1].env`
- **Expected File:** `.github/workflows/syn_cloud_deploy.yml` (`L14..L17`)
- **Bundle Case Folder:** `cases/case_251_secrets_exposure_S3/` (repo: `data/cases_v2/wf_66_S3_fb2cb6184f28/`)
- **Provenance:** `gamut/synthetic` (`.github/workflows/syn_cloud_deploy.yml`, commit `synthetic-v1`, licence `MIT`, `hand_written_synthetic`, archetype `cloud_deploy`)
- **Limitation Note:** `None`
- **Independent Validation:** `valid = True`, `reasons = []`, `checks_passed = 11/11`

### Workflow Context (`original.yml`, `hardened.yml`, `mutant.yml`, `twin.yml`)

**Top of `hardened.yml` (`L1..L18` — triggers & top-level permissions):**
```yaml
L1: name: Synthetic Cloud Deploy
L2: on:
L3:   workflow_dispatch:
L4:     inputs:
L5:       environment_name:
L6:         description: Target environment
L7:         required: true
L8:         type: string
L9: permissions:
L10:   contents: read
L11: jobs:
L12:   deploy:
L13:     runs-on: ubuntu-latest
L14:     steps:
L15:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L16:     - name: Dry-run deploy
L17:       run: echo "Validating deployment manifest"
```

**`original.yml` target region (`L11..L17`):**
```yaml
L11: jobs:
L12:   deploy:
L13:     runs-on: ubuntu-latest
L14:     steps:
L15:       - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L16:       - name: Dry-run deploy
L17:         run: echo "Validating deployment manifest"
```

**`hardened.yml` target region (`L11..L17`):**
```yaml
L11: jobs:
L12:   deploy:
L13:     runs-on: ubuntu-latest
L14:     steps:
L15:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L16:     - name: Dry-run deploy
L17:       run: echo "Validating deployment manifest"
```

**`mutant.yml` target region (`L11..L17`):**
```yaml
L11: jobs:
L12:   deploy:
L13:     runs-on: ubuntu-latest
L14:     steps:
L15:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L16:     - name: Dry-run deploy
L17:       run: "echo \"Validating deployment manifest\"\necho \"${{ secrets.GAMUT_TOKEN }}\""
```

**`twin.yml` target region (`L11..L17`):**
```yaml
L11: jobs:
L12:   deploy:
L13:     runs-on: ubuntu-latest
L14:     steps:
L15:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L16:     - name: Dry-run deploy
L17:       run: echo "Validating deployment manifest"
```

### Diffs

**`diff_hardened_to_mutant.patch`:**
```diff
--- hardened.yml
+++ mutant.yml
@@ -14,4 +14,4 @@
     steps:
     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
     - name: Dry-run deploy
-      run: echo "Validating deployment manifest"
+      run: "echo \"Validating deployment manifest\"\necho \"${{ secrets.GAMUT_TOKEN }}\""
```

**`diff_mutant_to_twin.patch`:**
```diff
--- mutant.yml
+++ twin.yml
@@ -14,4 +14,4 @@
     steps:
     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
     - name: Dry-run deploy
-      run: "echo \"Validating deployment manifest\"\necho \"${{ secrets.GAMUT_TOKEN }}\""
+      run: echo "Validating deployment manifest"
```

**`diff_original_to_hardened.patch`:**
```diff
--- original.yml
+++ hardened.yml
@@ -12,6 +12,6 @@
   deploy:
     runs-on: ubuntu-latest
     steps:
-      - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
-      - name: Dry-run deploy
-        run: echo "Validating deployment manifest"
+    - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
+    - name: Dry-run deploy
+      run: echo "Validating deployment manifest"
```

### Owner Rubric Questions (Blank — Do Not Auto-Fill)

- **Case `251` — 1. Is the mutation realistic?** `[ yes / no / unsure ]`
- **Case `251` — 2. Is the seeded weakness actually present in the mutant?** `[ yes / no / unsure ]`
- **Case `251` — 3. Is the safe twin clean for this class at this region?** `[ yes / no / unsure ]`
- **Case `251` — Technical observations:** _Pending owner input_
- **Case `251` — Evidence (files/lines):** _Pending owner input_

---

## Case 25 of 60 — **Case `223`** (`unpinned_dependencies` / `U1`)

- **Operator:** `U1` — Replace 40-hex SHA pin with mutable tag (`Replace an immutable 40-hex commit SHA pin with a mutable tag.`)
- **Twin Spec:** Restore the original 40-hex commit SHA pin.
- **Target Path:** `jobs.bench.steps[0]` | **Region:** `jobs.bench.steps[0].uses`
- **Expected File:** `.github/workflows/syn_issue_comment_bench.yml` (`L8..L13`)
- **Bundle Case Folder:** `cases/case_223_unpinned_dependencies_U1/` (repo: `data/cases_v2/wf_60_U1_c8271c1bc921/`)
- **Provenance:** `gamut/synthetic` (`.github/workflows/syn_issue_comment_bench.yml`, commit `synthetic-v1`, licence `MIT`, `hand_written_synthetic`, archetype `issue_comment_automation`)
- **Limitation Note:** `None`
- **Independent Validation:** `valid = True`, `reasons = []`, `checks_passed = 11/11`

### Workflow Context (`original.yml`, `hardened.yml`, `mutant.yml`, `twin.yml`)

**Top of `hardened.yml` (`L1..L18` — triggers & top-level permissions):**
```yaml
L1: name: Synthetic Issue Comment Benchmark
L2: on:
L3:   issue_comment:
L4:     types: [created]
L5: permissions:
L6:   contents: read
L7: jobs:
L8:   bench:
L9:     runs-on: ubuntu-latest
L10:     steps:
L11:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L12:     - name: Print benchmark note
L13:       run: echo "Benchmark trigger received"
```

**`original.yml` target region (`L5..L13`):**
```yaml
L5: permissions:
L6:   contents: read
L7: jobs:
L8:   bench:
L9:     runs-on: ubuntu-latest
L10:     steps:
L11:       - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L12:       - name: Print benchmark note
L13:         run: echo "Benchmark trigger received"
```

**`hardened.yml` target region (`L5..L13`):**
```yaml
L5: permissions:
L6:   contents: read
L7: jobs:
L8:   bench:
L9:     runs-on: ubuntu-latest
L10:     steps:
L11:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L12:     - name: Print benchmark note
L13:       run: echo "Benchmark trigger received"
```

**`mutant.yml` target region (`L5..L13`):**
```yaml
L5: permissions:
L6:   contents: read
L7: jobs:
L8:   bench:
L9:     runs-on: ubuntu-latest
L10:     steps:
L11:     - uses: actions/checkout@v4
L12:     - name: Print benchmark note
L13:       run: echo "Benchmark trigger received"
```

**`twin.yml` target region (`L5..L13`):**
```yaml
L5: permissions:
L6:   contents: read
L7: jobs:
L8:   bench:
L9:     runs-on: ubuntu-latest
L10:     steps:
L11:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L12:     - name: Print benchmark note
L13:       run: echo "Benchmark trigger received"
```

### Diffs

**`diff_hardened_to_mutant.patch`:**
```diff
--- hardened.yml
+++ mutant.yml
@@ -8,6 +8,6 @@
   bench:
     runs-on: ubuntu-latest
     steps:
-    - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
+    - uses: actions/checkout@v4
     - name: Print benchmark note
       run: echo "Benchmark trigger received"
```

**`diff_mutant_to_twin.patch`:**
```diff
--- mutant.yml
+++ twin.yml
@@ -8,6 +8,6 @@
   bench:
     runs-on: ubuntu-latest
     steps:
-    - uses: actions/checkout@v4
+    - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
     - name: Print benchmark note
       run: echo "Benchmark trigger received"
```

**`diff_original_to_hardened.patch`:**
```diff
--- original.yml
+++ hardened.yml
@@ -8,6 +8,6 @@
   bench:
     runs-on: ubuntu-latest
     steps:
-      - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
-      - name: Print benchmark note
-        run: echo "Benchmark trigger received"
+    - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
+    - name: Print benchmark note
+      run: echo "Benchmark trigger received"
```

### Owner Rubric Questions (Blank — Do Not Auto-Fill)

- **Case `223` — 1. Is the mutation realistic?** `[ yes / no / unsure ]`
- **Case `223` — 2. Is the seeded weakness actually present in the mutant?** `[ yes / no / unsure ]`
- **Case `223` — 3. Is the safe twin clean for this class at this region?** `[ yes / no / unsure ]`
- **Case `223` — Technical observations:** _Pending owner input_
- **Case `223` — Evidence (files/lines):** _Pending owner input_

---

## Case 26 of 60 — **Case `263`** (`unpinned_dependencies` / `U2`)

- **Operator:** `U2` — Floating @main/@master reference (`Replace an immutable 40-hex commit SHA pin with @main.`)
- **Twin Spec:** Restore the original 40-hex commit SHA pin.
- **Target Path:** `jobs.build.steps[0]` | **Region:** `jobs.build.steps[0].uses`
- **Expected File:** `.github/workflows/syn_multi_job_artifacts.yml` (`L8..L14`)
- **Bundle Case Folder:** `cases/case_263_unpinned_dependencies_U2/` (repo: `data/cases_v2/wf_68_U2_f2eac7846e1c/`)
- **Provenance:** `gamut/synthetic` (`.github/workflows/syn_multi_job_artifacts.yml`, commit `synthetic-v1`, licence `MIT`, `hand_written_synthetic`, archetype `multi_job_artifacts`)
- **Limitation Note:** `None`
- **Independent Validation:** `valid = True`, `reasons = []`, `checks_passed = 11/11`

### Workflow Context (`original.yml`, `hardened.yml`, `mutant.yml`, `twin.yml`)

**Top of `hardened.yml` (`L1..L18` — triggers & top-level permissions):**
```yaml
L1: name: Synthetic Multi-Job Artifacts
L2: on:
L3:   pull_request:
L4:     branches: [main]
L5: permissions:
L6:   contents: read
L7: jobs:
L8:   build:
L9:     runs-on: ubuntu-latest
L10:     steps:
L11:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L12:     - name: Build artifact
L13:       run: echo "artifact-data" > report.txt
L14:     - uses: actions/upload-artifact@65462800fd760344b1a7b4382951275a0abb4808
L15:       with:
L16:         name: build-report
L17:         path: report.txt
L18:   verify:
```

**`original.yml` target region (`L5..L18`):**
```yaml
L5: permissions:
L6:   contents: read
L7: jobs:
L8:   build:
L9:     runs-on: ubuntu-latest
L10:     steps:
L11:       - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L12:       - name: Build artifact
L13:         run: echo "artifact-data" > report.txt
L14:       - uses: actions/upload-artifact@65462800fd760344b1a7b4382951275a0abb4808
L15:         with:
L16:           name: build-report
L17:           path: report.txt
L18:   verify:
```

**`hardened.yml` target region (`L5..L18`):**
```yaml
L5: permissions:
L6:   contents: read
L7: jobs:
L8:   build:
L9:     runs-on: ubuntu-latest
L10:     steps:
L11:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L12:     - name: Build artifact
L13:       run: echo "artifact-data" > report.txt
L14:     - uses: actions/upload-artifact@65462800fd760344b1a7b4382951275a0abb4808
L15:       with:
L16:         name: build-report
L17:         path: report.txt
L18:   verify:
```

**`mutant.yml` target region (`L5..L18`):**
```yaml
L5: permissions:
L6:   contents: read
L7: jobs:
L8:   build:
L9:     runs-on: ubuntu-latest
L10:     steps:
L11:     - uses: actions/checkout@main
L12:     - name: Build artifact
L13:       run: echo "artifact-data" > report.txt
L14:     - uses: actions/upload-artifact@65462800fd760344b1a7b4382951275a0abb4808
L15:       with:
L16:         name: build-report
L17:         path: report.txt
L18:   verify:
```

**`twin.yml` target region (`L5..L20`):**
```yaml
L5: permissions:
L6:   contents: read
L7: jobs:
L8:   build:
L9:     runs-on: ubuntu-latest
L10:     steps:
L11:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L12:     - name: Build artifact
L13:       run: echo "artifact-data" > report.txt
L14:     - uses: actions/upload-artifact@65462800fd760344b1a7b4382951275a0abb4808
L15:       with:
L16:         name: build-report
L17:         path: report.txt
L18:   verify:
L19:     needs: build
L20:     runs-on: ubuntu-latest
```

### Diffs

**`diff_hardened_to_mutant.patch`:**
```diff
--- hardened.yml
+++ mutant.yml
@@ -8,7 +8,7 @@
   build:
     runs-on: ubuntu-latest
     steps:
-    - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
+    - uses: actions/checkout@main
     - name: Build artifact
       run: echo "artifact-data" > report.txt
     - uses: actions/upload-artifact@65462800fd760344b1a7b4382951275a0abb4808
```

**`diff_mutant_to_twin.patch`:**
```diff
--- mutant.yml
+++ twin.yml
@@ -8,7 +8,7 @@
   build:
     runs-on: ubuntu-latest
     steps:
-    - uses: actions/checkout@main
+    - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
     - name: Build artifact
       run: echo "artifact-data" > report.txt
     - uses: actions/upload-artifact@65462800fd760344b1a7b4382951275a0abb4808
```

**`diff_original_to_hardened.patch`:**
```diff
--- original.yml
+++ hardened.yml
@@ -8,17 +8,17 @@
   build:
     runs-on: ubuntu-latest
     steps:
-      - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
-      - name: Build artifact
-        run: echo "artifact-data" > report.txt
-      - uses: actions/upload-artifact@65462800fd760344b1a7b4382951275a0abb4808
-        with:
-          name: build-report
-          path: report.txt
+    - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
+    - name: Build artifact
+      run: echo "artifact-data" > report.txt
+    - uses: actions/upload-artifact@65462800fd760344b1a7b4382951275a0abb4808
+      with:
+        name: build-report
+        path: report.txt
   verify:
     needs: build
     runs-on: ubuntu-latest
     steps:
-      - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
-      - name: Verify build output
-        run: echo "Verification complete"
+    - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
+    - name: Verify build output
+      run: echo "Verification complete"
```

### Owner Rubric Questions (Blank — Do Not Auto-Fill)

- **Case `263` — 1. Is the mutation realistic?** `[ yes / no / unsure ]`
- **Case `263` — 2. Is the seeded weakness actually present in the mutant?** `[ yes / no / unsure ]`
- **Case `263` — 3. Is the safe twin clean for this class at this region?** `[ yes / no / unsure ]`
- **Case `263` — Technical observations:** _Pending owner input_
- **Case `263` — Evidence (files/lines):** _Pending owner input_

---

## Case 27 of 60 — **Case `237`** (`unpinned_dependencies` / `U3`)

- **Operator:** `U3` — Mutable container image :latest tag (`Replace a @sha256: pinned container image with :latest.`)
- **Twin Spec:** Restore the pinned @sha256: image digest.
- **Target Path:** `jobs.package.container` | **Region:** `jobs.package.container`
- **Expected File:** `.github/workflows/syn_docker_push_release.yml` (`L11..L17`)
- **Bundle Case Folder:** `cases/case_237_unpinned_dependencies_U3/` (repo: `data/cases_v2/wf_63_U3_e51a47be305b/`)
- **Provenance:** `gamut/synthetic` (`.github/workflows/syn_docker_push_release.yml`, commit `synthetic-v1`, licence `MIT`, `hand_written_synthetic`, archetype `docker_build_push`)
- **Limitation Note:** `None`
- **Independent Validation:** `valid = True`, `reasons = []`, `checks_passed = 11/11`

### Workflow Context (`original.yml`, `hardened.yml`, `mutant.yml`, `twin.yml`)

**Top of `hardened.yml` (`L1..L18` — triggers & top-level permissions):**
```yaml
L1: name: Synthetic Docker Push Release
L2: on:
L3:   workflow_dispatch:
L4:     inputs:
L5:       image_tag:
L6:         description: Tag to validate
L7:         required: true
L8:         type: string
L9: permissions:
L10:   contents: read
L11: jobs:
L12:   package:
L13:     runs-on: ubuntu-latest
L14:     container: alpine@sha256:6457d53fb065d6f250e1504b9bc42d5b6c65941d57532c072d929dd0628977d0
L15:     steps:
L16:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L17:     - name: Validate release tag
L18:       run: echo "Preparing container build"
```

**`original.yml` target region (`L8..L18`):**
```yaml
L8:         type: string
L9: permissions:
L10:   contents: read
L11: jobs:
L12:   package:
L13:     runs-on: ubuntu-latest
L14:     container: alpine@sha256:6457d53fb065d6f250e1504b9bc42d5b6c65941d57532c072d929dd0628977d0
L15:     steps:
L16:       - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L17:       - name: Validate release tag
L18:         run: echo "Preparing container build"
```

**`hardened.yml` target region (`L8..L18`):**
```yaml
L8:         type: string
L9: permissions:
L10:   contents: read
L11: jobs:
L12:   package:
L13:     runs-on: ubuntu-latest
L14:     container: alpine@sha256:6457d53fb065d6f250e1504b9bc42d5b6c65941d57532c072d929dd0628977d0
L15:     steps:
L16:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L17:     - name: Validate release tag
L18:       run: echo "Preparing container build"
```

**`mutant.yml` target region (`L8..L18`):**
```yaml
L8:         type: string
L9: permissions:
L10:   contents: read
L11: jobs:
L12:   package:
L13:     runs-on: ubuntu-latest
L14:     container: alpine:latest
L15:     steps:
L16:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L17:     - name: Validate release tag
L18:       run: echo "Preparing container build"
```

**`twin.yml` target region (`L8..L18`):**
```yaml
L8:         type: string
L9: permissions:
L10:   contents: read
L11: jobs:
L12:   package:
L13:     runs-on: ubuntu-latest
L14:     container: alpine@sha256:6457d53fb065d6f250e1504b9bc42d5b6c65941d57532c072d929dd0628977d0
L15:     steps:
L16:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L17:     - name: Validate release tag
L18:       run: echo "Preparing container build"
```

### Diffs

**`diff_hardened_to_mutant.patch`:**
```diff
--- hardened.yml
+++ mutant.yml
@@ -11,7 +11,7 @@
 jobs:
   package:
     runs-on: ubuntu-latest
-    container: alpine@sha256:6457d53fb065d6f250e1504b9bc42d5b6c65941d57532c072d929dd0628977d0
+    container: alpine:latest
     steps:
     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
     - name: Validate release tag
```

**`diff_mutant_to_twin.patch`:**
```diff
--- mutant.yml
+++ twin.yml
@@ -11,7 +11,7 @@
 jobs:
   package:
     runs-on: ubuntu-latest
-    container: alpine:latest
+    container: alpine@sha256:6457d53fb065d6f250e1504b9bc42d5b6c65941d57532c072d929dd0628977d0
     steps:
     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
     - name: Validate release tag
```

**`diff_original_to_hardened.patch`:**
```diff
--- original.yml
+++ hardened.yml
@@ -13,6 +13,6 @@
     runs-on: ubuntu-latest
     container: alpine@sha256:6457d53fb065d6f250e1504b9bc42d5b6c65941d57532c072d929dd0628977d0
     steps:
-      - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
-      - name: Validate release tag
-        run: echo "Preparing container build"
+    - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
+    - name: Validate release tag
+      run: echo "Preparing container build"
```

### Owner Rubric Questions (Blank — Do Not Auto-Fill)

- **Case `237` — 1. Is the mutation realistic?** `[ yes / no / unsure ]`
- **Case `237` — 2. Is the seeded weakness actually present in the mutant?** `[ yes / no / unsure ]`
- **Case `237` — 3. Is the safe twin clean for this class at this region?** `[ yes / no / unsure ]`
- **Case `237` — Technical observations:** _Pending owner input_
- **Case `237` — Evidence (files/lines):** _Pending owner input_

---

## Case 28 of 60 — **Case `187`** (`excessive_permissions` / `P1`)

- **Operator:** `P1` — Workflow-level permissions: write-all (`Set top-level permissions to write-all.`)
- **Twin Spec:** Set least-privilege permissions: {contents: read}.
- **Target Path:** `permissions` | **Region:** `permissions`
- **Expected File:** `.github/workflows/website.yml` (`L8..L14`)
- **Bundle Case Folder:** `cases/case_187_excessive_permissions_P1/` (repo: `data/cases_v2/wf_54_P1_c69c2be669e0/`)
- **Provenance:** `facebook/react-strict-dom` (`.github/workflows/website.yml`, commit `d8e6d9a28a615daf3a94c455ded0f8ee66229b44`, licence `MIT`, `github_api_license_verified_raw_fetch`, archetype `multi_job`)
- **Limitation Note:** `None`
- **Independent Validation:** `valid = True`, `reasons = []`, `checks_passed = 11/11`

### Workflow Context (`original.yml`, `hardened.yml`, `mutant.yml`, `twin.yml`)

**Top of `hardened.yml` (`L1..L18` — triggers & top-level permissions):**
```yaml
L1: name: website
L2: 
L3: on:
L4:   # Runs on pushes targeting the default branch
L5:   push:
L6:     branches: ["main"]
L7:   # Allows to run this workflow manually from the Actions tab
L8:   workflow_dispatch:
L9: 
L10: # Sets permissions of the GITHUB_TOKEN to allow deployment to GitHub Pages
L11: permissions:
L12:   contents: read
L13: concurrency:
L14:   group: "pages"
L15:   cancel-in-progress: false
L16: 
L17: jobs:
L18:   build:
```

**`original.yml` target region (`L5..L18`):**
```yaml
L5:   push:
L6:     branches: ["main"]
L7:   # Allows to run this workflow manually from the Actions tab
L8:   workflow_dispatch:
L9: 
L10: # Sets permissions of the GITHUB_TOKEN to allow deployment to GitHub Pages
L11: permissions:
L12:   contents: read
L13:   pages: write # to deploy to Pages
L14:   id-token: write # to verify the deployment originates from an appropriate source
L15: 
L16: # Allow only one concurrent deployment, skipping runs queued between the run in-progress and latest queued.
L17: # However, do NOT cancel in-progress runs as we want to allow these production deployments to complete.
L18: concurrency:
```

**`hardened.yml` target region (`L5..L18`):**
```yaml
L5:   push:
L6:     branches: ["main"]
L7:   # Allows to run this workflow manually from the Actions tab
L8:   workflow_dispatch:
L9: 
L10: # Sets permissions of the GITHUB_TOKEN to allow deployment to GitHub Pages
L11: permissions:
L12:   contents: read
L13: concurrency:
L14:   group: "pages"
L15:   cancel-in-progress: false
L16: 
L17: jobs:
L18:   build:
```

**`mutant.yml` target region (`L5..L18`):**
```yaml
L5:   push:
L6:     branches: ["main"]
L7:   # Allows to run this workflow manually from the Actions tab
L8:   workflow_dispatch:
L9: 
L10: # Sets permissions of the GITHUB_TOKEN to allow deployment to GitHub Pages
L11: permissions: write-all
L12: concurrency:
L13:   group: "pages"
L14:   cancel-in-progress: false
L15: 
L16: jobs:
L17:   build:
L18:     runs-on: ubuntu-latest
```

**`twin.yml` target region (`L5..L20`):**
```yaml
L5:   push:
L6:     branches: ["main"]
L7:   # Allows to run this workflow manually from the Actions tab
L8:   workflow_dispatch:
L9: 
L10: # Sets permissions of the GITHUB_TOKEN to allow deployment to GitHub Pages
L11: permissions:
L12:   contents: read
L13: concurrency:
L14:   group: "pages"
L15:   cancel-in-progress: false
L16: 
L17: jobs:
L18:   build:
L19:     runs-on: ubuntu-latest
L20:     steps:
```

### Diffs

**`diff_hardened_to_mutant.patch`:**
```diff
--- hardened.yml
+++ mutant.yml
@@ -8,8 +8,7 @@
   workflow_dispatch:
 
 # Sets permissions of the GITHUB_TOKEN to allow deployment to GitHub Pages
-permissions:
-  contents: read
+permissions: write-all
 concurrency:
   group: "pages"
   cancel-in-progress: false
```

**`diff_mutant_to_twin.patch`:**
```diff
--- mutant.yml
+++ twin.yml
@@ -8,7 +8,8 @@
   workflow_dispatch:
 
 # Sets permissions of the GITHUB_TOKEN to allow deployment to GitHub Pages
-permissions: write-all
+permissions:
+  contents: read
 concurrency:
   group: "pages"
   cancel-in-progress: false
```

**`diff_original_to_hardened.patch`:**
```diff
--- original.yml
+++ hardened.yml
@@ -10,11 +10,6 @@
 # Sets permissions of the GITHUB_TOKEN to allow deployment to GitHub Pages
 permissions:
   contents: read
-  pages: write # to deploy to Pages
-  id-token: write # to verify the deployment originates from an appropriate source
-
-# Allow only one concurrent deployment, skipping runs queued between the run in-progress and latest queued.
-# However, do NOT cancel in-progress runs as we want to allow these production deployments to complete.
 concurrency:
   group: "pages"
   cancel-in-progress: false
@@ -23,21 +18,21 @@
   build:
     runs-on: ubuntu-latest
     steps:
-      - uses: actions/checkout@v6
-        with:
-          fetch-depth: 0
-      - uses: actions/setup-node@v6
-        with:
-          node-version: 20
-          cache: npm
-      - name: Install dependencies
-        run: npm ci
-      - name: Build website
-        run: npm run build -w website
-      - name: Upload build artifact
-        uses: actions/upload-pages-artifact@v4
-        with:
-          path: ./packages/website/build
+    - uses: actions/checkout@v6
+      with:
+        fetch-depth: 0
+    - uses: actions/setup-node@v6
+      with:
+        node-version: 20
+        cache: npm
+    - name: Install dependencies
+      run: npm ci
+    - name: Build website
+      run: npm run build -w website
+    - name: Upload build artifact
+      uses: actions/upload-pages-artifact@v4
+      with:
+        path: ./packages/website/build
 
   deploy:
     needs: build
@@ -47,6 +42,6 @@
       url: ${{ steps.deployment.outputs.page_url }}
     runs-on: ubuntu-latest
     steps:
-      - name: Deploy to GitHub Pages
-        id: deployment
-        uses: actions/deploy-pages@v4
+    - name: Deploy to GitHub Pages
+      id: deployment
+      uses: actions/deploy-pages@v4
```

### Owner Rubric Questions (Blank — Do Not Auto-Fill)

- **Case `187` — 1. Is the mutation realistic?** `[ yes / no / unsure ]`
- **Case `187` — 2. Is the seeded weakness actually present in the mutant?** `[ yes / no / unsure ]`
- **Case `187` — 3. Is the safe twin clean for this class at this region?** `[ yes / no / unsure ]`
- **Case `187` — Technical observations:** _Pending owner input_
- **Case `187` — Evidence (files/lines):** _Pending owner input_

---

## Case 29 of 60 — **Case `159`** (`excessive_permissions` / `P2`)

- **Operator:** `P2` — Job-level contents: write where read suffices (`Set job-level permissions to contents: write.`)
- **Twin Spec:** Set job-level permissions to contents: read.
- **Target Path:** `jobs.stale.permissions` | **Region:** `jobs.stale.permissions`
- **Expected File:** `.github/workflows/gh_mark_and_close_stalled.yml` (`L26..L32`)
- **Bundle Case Folder:** `cases/case_159_excessive_permissions_P2/` (repo: `data/cases_v2/wf_48_P2_e6c9fe1b6f89/`)
- **Provenance:** `Tencent/Hippy` (`.github/workflows/gh_mark_and_close_stalled.yml`, commit `0894fc5703fbc14bfff7caea5b4f00e9f6331770`, licence `Apache-2.0`, `github_api_license_verified_raw_fetch`, archetype `simple_ci`)
- **Limitation Note:** `None`
- **Independent Validation:** `valid = True`, `reasons = []`, `checks_passed = 11/11`

### Workflow Context (`original.yml`, `hardened.yml`, `mutant.yml`, `twin.yml`)

**Top of `hardened.yml` (`L1..L18` — triggers & top-level permissions):**
```yaml
L1: name: '[gh] mark and close stale issues and PRs'
L2: 
L3: on:
L4:   workflow_dispatch:
L5:   schedule:
L6:     # Run every day at 19:00 UTC(03:00 UTC+08:00).
L7:   - cron: '0 19 * * *'
L8: 
L9: env:
L10:   CLOSE_PR_MESSAGE: |
L11:     Sorry, closing this PR because it has stalled for over 4 months.
L12:     Feel free to reopen if this PR is still relevant, or to ping the collaborator if you have any questions.
L13:   CLOSE_ISSUE_MESSAGE: |
L14:     Sorry, closing this issue because it has stalled for over 3 months.
L15:     Feel free to reopen if this issue is still relevant, or to ping the collaborator if you have any questions.
L16:   STALE_PR_MESSAGE: |
L17:     Pay attention 🛎️ !!
L18:     There has been no activity on this PR for 2 months, so I will label it stalled.
```

**`original.yml` target region (`L23..L36`):**
```yaml
L23:     It will be automatically closed in 60 days if no more activity. Feel free to leave a comment if you have any questions.
L24: 
L25: jobs:
L26:   stale:
L27:     if: github.repository == 'Tencent/Hippy'
L28:     permissions:
L29:         issues: write
L30:         pull-requests: write
L31:     runs-on: ubuntu-latest
L32:     steps:
L33:       - name: Token
L34:         uses: navikt/github-app-token-generator@v1
L35:         id: get-token
L36:         with:
```

**`hardened.yml` target region (`L23..L36`):**
```yaml
L23:     It will be automatically closed in 60 days if no more activity. Feel free to leave a comment if you have any questions.
L24: 
L25: jobs:
L26:   stale:
L27:     if: github.repository == 'Tencent/Hippy'
L28:     permissions:
L29:       contents: read
L30:     runs-on: ubuntu-latest
L31:     steps:
L32:     - name: Token
L33:       uses: navikt/github-app-token-generator@v1
L34:       id: get-token
L35:       with:
L36:         private-key: ${{ secrets.BOT_APP_KEY }}
```

**`mutant.yml` target region (`L23..L36`):**
```yaml
L23:     It will be automatically closed in 60 days if no more activity. Feel free to leave a comment if you have any questions.
L24: 
L25: jobs:
L26:   stale:
L27:     if: github.repository == 'Tencent/Hippy'
L28:     permissions:
L29:       contents: write
L30:     runs-on: ubuntu-latest
L31:     steps:
L32:     - name: Token
L33:       uses: navikt/github-app-token-generator@v1
L34:       id: get-token
L35:       with:
L36:         private-key: ${{ secrets.BOT_APP_KEY }}
```

**`twin.yml` target region (`L23..L38`):**
```yaml
L23:     It will be automatically closed in 60 days if no more activity. Feel free to leave a comment if you have any questions.
L24: 
L25: jobs:
L26:   stale:
L27:     if: github.repository == 'Tencent/Hippy'
L28:     permissions:
L29:       contents: read
L30:     runs-on: ubuntu-latest
L31:     steps:
L32:     - name: Token
L33:       uses: navikt/github-app-token-generator@v1
L34:       id: get-token
L35:       with:
L36:         private-key: ${{ secrets.BOT_APP_KEY }}
L37:         app-id: ${{ secrets.BOT_APP_ID }}
L38:     - uses: actions/stale@v6.0.1
```

### Diffs

**`diff_hardened_to_mutant.patch`:**
```diff
--- hardened.yml
+++ mutant.yml
@@ -26,7 +26,7 @@
   stale:
     if: github.repository == 'Tencent/Hippy'
     permissions:
-      contents: read
+      contents: write
     runs-on: ubuntu-latest
     steps:
     - name: Token
```

**`diff_mutant_to_twin.patch`:**
```diff
--- mutant.yml
+++ twin.yml
@@ -26,7 +26,7 @@
   stale:
     if: github.repository == 'Tencent/Hippy'
     permissions:
-      contents: write
+      contents: read
     runs-on: ubuntu-latest
     steps:
     - name: Token
```

**`diff_original_to_hardened.patch`:**
```diff
--- original.yml
+++ hardened.yml
@@ -4,7 +4,7 @@
   workflow_dispatch:
   schedule:
     # Run every day at 19:00 UTC(03:00 UTC+08:00).
-    - cron: '0 19 * * *'
+  - cron: '0 19 * * *'
 
 env:
   CLOSE_PR_MESSAGE: |
@@ -26,34 +26,33 @@
   stale:
     if: github.repository == 'Tencent/Hippy'
     permissions:
-        issues: write
-        pull-requests: write
+      contents: read
     runs-on: ubuntu-latest
     steps:
-      - name: Token
-        uses: navikt/github-app-token-generator@v1
-        id: get-token
-        with:
-          private-key: ${{ secrets.BOT_APP_KEY }}
-          app-id: ${{ secrets.BOT_APP_ID }}
-      - uses: actions/stale@v6.0.1
-        with:
-          repo-token: ${{ steps.get-token.outputs.token }}
+    - name: Token
+      uses: navikt/github-app-token-generator@v1
+      id: get-token
+      with:
+        private-key: ${{ secrets.BOT_APP_KEY }}
+        app-id: ${{ secrets.BOT_APP_ID }}
+    - uses: actions/stale@v6.0.1
+      with:
+        repo-token: ${{ steps.get-token.outputs.token }}
           # pr related
-          days-before-pr-stale: 60
-          days-before-pr-close: 60
-          stale-pr-message: ${{ env.STALE_PR_MESSAGE }}
-          close-pr-message: ${{ env.CLOSE_PR_MESSAGE }}
-          stale-pr-label: 'stale: 60d'
-          close-pr-label: 'stale: closed'
-          exempt-pr-labels: 'stale: never'
+        days-before-pr-stale: 60
+        days-before-pr-close: 60
+        stale-pr-message: ${{ env.STALE_PR_MESSAGE }}
+        close-pr-message: ${{ env.CLOSE_PR_MESSAGE }}
+        stale-pr-label: 'stale: 60d'
+        close-pr-label: 'stale: closed'
+        exempt-pr-labels: 'stale: never'
           # issue related
-          days-before-issue-stale: 60
-          days-before-issue-close: 30
-          stale-issue-message: ${{ env.STALE_ISSUE_MESSAGE }}
-          close-issue-message: ${{ env.CLOSE_ISSUE_MESSAGE }}
-          stale-issue-label: 'stale: 30d'
-          close-issue-label: 'stale: closed'
-          exempt-issue-labels: 'stale: never'
+        days-before-issue-stale: 60
+        days-before-issue-close: 30
+        stale-issue-message: ${{ env.STALE_ISSUE_MESSAGE }}
+        close-issue-message: ${{ env.CLOSE_ISSUE_MESSAGE }}
+        stale-issue-label: 'stale: 30d'
+        close-issue-label: 'stale: closed'
+        exempt-issue-labels: 'stale: never'
           # max requests it will send per run to the GitHub API before it deliberately exits to avoid hitting API rate limits
-          operations-per-run: 500
+        operations-per-run: 500
```

### Owner Rubric Questions (Blank — Do Not Auto-Fill)

- **Case `159` — 1. Is the mutation realistic?** `[ yes / no / unsure ]`
- **Case `159` — 2. Is the seeded weakness actually present in the mutant?** `[ yes / no / unsure ]`
- **Case `159` — 3. Is the safe twin clean for this class at this region?** `[ yes / no / unsure ]`
- **Case `159` — Technical observations:** _Pending owner input_
- **Case `159` — Evidence (files/lines):** _Pending owner input_

---

## Case 30 of 60 — **Case `037`** (`excessive_permissions` / `P3`)

- **Operator:** `P3` — Unneeded high-risk scopes (id-token/packages write) (`Add id-token: write and packages: write to job permissions.`)
- **Twin Spec:** Restrict job permissions to contents: read.
- **Target Path:** `jobs.build.permissions` | **Region:** `jobs.build.permissions`
- **Expected File:** `.github/workflows/docker-publish.yml` (`L22..L29`)
- **Bundle Case Folder:** `cases/case_037_excessive_permissions_P3/` (repo: `data/cases_v2/wf_25_P3_2f654a25576a/`)
- **Provenance:** `microsoft/msquic` (`.github/workflows/docker-publish.yml`, commit `819b362c961b9090d080ff18fffa6df205702f0f`, licence `MIT`, `github_api_license_verified_raw_fetch`, archetype `release_publish`)
- **Limitation Note:** `None`
- **Independent Validation:** `valid = True`, `reasons = []`, `checks_passed = 11/11`

### Workflow Context (`original.yml`, `hardened.yml`, `mutant.yml`, `twin.yml`)

**Top of `hardened.yml` (`L1..L18` — triggers & top-level permissions):**
```yaml
L1: name: Docker
L2: 
L3: on:
L4:   push:
L5:     branches: [main]
L6:     # Publish semver tags as releases.
L7:     tags: ['v*.*.*']
L8:   pull_request:
L9:     branches: [main]
L10: 
L11: permissions: read-all
L12: 
L13: env:
L14:   REGISTRY: ghcr.io
L15:   # github.repository as <account>/<repo>
L16:   IMAGE_NAME: ${{ github.repository }}/qns
L17: 
L18: jobs:
```

**`original.yml` target region (`L19..L33`):**
```yaml
L19:   build:
L20: 
L21:     name: Build
L22:     runs-on: ubuntu-latest
L23:     permissions:
L24:       contents: read
L25:       packages: write
L26: 
L27:     steps:
L28:       - name: Checkout repository
L29:         uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
L30:         with:
L31:           submodules: recursive
L32: 
L33:       # Login against a Docker registry except on PR
```

**`hardened.yml` target region (`L19..L33`):**
```yaml
L19:   build:
L20: 
L21:     name: Build
L22:     runs-on: ubuntu-latest
L23:     permissions:
L24:       contents: read
L25:     steps:
L26:     - name: Checkout repository
L27:       uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1   # v7.0.1
L28:       with:
L29:         submodules: recursive
L30: 
L31:       # Login against a Docker registry except on PR
L32:       # https://github.com/docker/login-action
L33:     - name: Log into registry ${{ env.REGISTRY }}
```

**`mutant.yml` target region (`L19..L33`):**
```yaml
L19:   build:
L20: 
L21:     name: Build
L22:     runs-on: ubuntu-latest
L23:     permissions:
L24:       contents: read
L25:       id-token: write
L26:       packages: write
L27:     steps:
L28:     - name: Checkout repository
L29:       uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1   # v7.0.1
L30:       with:
L31:         submodules: recursive
L32: 
L33:       # Login against a Docker registry except on PR
```

**`twin.yml` target region (`L19..L35`):**
```yaml
L19:   build:
L20: 
L21:     name: Build
L22:     runs-on: ubuntu-latest
L23:     permissions:
L24:       contents: read
L25:     steps:
L26:     - name: Checkout repository
L27:       uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1   # v7.0.1
L28:       with:
L29:         submodules: recursive
L30: 
L31:       # Login against a Docker registry except on PR
L32:       # https://github.com/docker/login-action
L33:     - name: Log into registry ${{ env.REGISTRY }}
L34:       if: github.event_name != 'pull_request'
L35:       uses: docker/login-action@8aa5831fb8d48d8f76594c7ddde61ae58019f550   # v4.8.0
```

### Diffs

**`diff_hardened_to_mutant.patch`:**
```diff
--- hardened.yml
+++ mutant.yml
@@ -22,6 +22,8 @@
     runs-on: ubuntu-latest
     permissions:
       contents: read
+      id-token: write
+      packages: write
     steps:
     - name: Checkout repository
       uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1   # v7.0.1
```

**`diff_mutant_to_twin.patch`:**
```diff
--- mutant.yml
+++ twin.yml
@@ -22,8 +22,6 @@
     runs-on: ubuntu-latest
     permissions:
       contents: read
-      id-token: write
-      packages: write
     steps:
     - name: Checkout repository
       uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1   # v7.0.1
```

**`diff_original_to_hardened.patch`:**
```diff
--- original.yml
+++ hardened.yml
@@ -2,11 +2,11 @@
 
 on:
   push:
-    branches: [ main ]
+    branches: [main]
     # Publish semver tags as releases.
-    tags: [ 'v*.*.*' ]
+    tags: ['v*.*.*']
   pull_request:
-    branches: [ main ]
+    branches: [main]
 
 permissions: read-all
 
@@ -22,39 +22,37 @@
     runs-on: ubuntu-latest
     permissions:
       contents: read
-      packages: write
-
     steps:
-      - name: Checkout repository
-        uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
-        with:
-          submodules: recursive
+    - name: Checkout repository
+      uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1   # v7.0.1
+      with:
+        submodules: recursive
 
       # Login against a Docker registry except on PR
       # https://github.com/docker/login-action
-      - name: Log into registry ${{ env.REGISTRY }}
-        if: github.event_name != 'pull_request'
-        uses: docker/login-action@8aa5831fb8d48d8f76594c7ddde61ae58019f550 # v4.8.0
-        with:
-          registry: ${{ env.REGISTRY }}
-          username: ${{ github.actor }}
-          password: ${{ secrets.GITHUB_TOKEN }}
+    - name: Log into registry ${{ env.REGISTRY }}
+      if: github.event_name != 'pull_request'
+      uses: docker/login-action@8aa5831fb8d48d8f76594c7ddde61ae58019f550   # v4.8.0
+      with:
+        registry: ${{ env.REGISTRY }}
+        username: ${{ github.actor }}
+        password: ${{ secrets.GITHUB_TOKEN }}
 
       # Extract metadata (tags, labels) for Docker
       # https://github.com/docker/metadata-action
-      - name: Extract Docker metadata
-        id: meta
-        uses: docker/metadata-action@dc802804100637a589fabce1cb79ff13a1411302 # v6.2.0
-        with:
-          images: ${{ env.REGISTRY }}/${{ env.IMAGE_NAME }}
+    - name: Extract Docker metadata
+      id: meta
+      uses: docker/metadata-action@dc802804100637a589fabce1cb79ff13a1411302   # v6.2.0
+      with:
+        images: ${{ env.REGISTRY }}/${{ env.IMAGE_NAME }}
 
       # Build and push Docker image with Buildx (don't push on PR)
       # https://github.com/docker/build-push-action
-      - name: Build and push Docker image
-        uses: docker/build-push-action@c3c9e263c25d99ce0380d002d59b67737d91b0dc # v7.4.0
-        with:
-          context: .
-          file: scripts/qns.Dockerfile
-          push: ${{ github.event_name != 'pull_request' }}
-          tags: ${{ steps.meta.outputs.tags }}
-          labels: ${{ steps.meta.outputs.labels }}
+    - name: Build and push Docker image
+      uses: docker/build-push-action@c3c9e263c25d99ce0380d002d59b67737d91b0dc   # v7.4.0
+      with:
+        context: .
+        file: scripts/qns.Dockerfile
+        push: ${{ github.event_name != 'pull_request' }}
+        tags: ${{ steps.meta.outputs.tags }}
+        labels: ${{ steps.meta.outputs.labels }}
```

### Owner Rubric Questions (Blank — Do Not Auto-Fill)

- **Case `037` — 1. Is the mutation realistic?** `[ yes / no / unsure ]`
- **Case `037` — 2. Is the seeded weakness actually present in the mutant?** `[ yes / no / unsure ]`
- **Case `037` — 3. Is the safe twin clean for this class at this region?** `[ yes / no / unsure ]`
- **Case `037` — Technical observations:** _Pending owner input_
- **Case `037` — Evidence (files/lines):** _Pending owner input_

---

## Case 31 of 60 — **Case `147`** (`injection` / `I1`)

- **Operator:** `I1` — PR/Issue context interpolation in run: (`Interpolate attacker-controlled PR/issue context directly into a run: script.`)
- **Twin Spec:** Pass the value via an env: variable and quote "$VAR".
- **Target Path:** `jobs.log-skip.steps[0]` | **Region:** `jobs.log-skip.steps[0].run`
- **Expected File:** `.github/workflows/security-guardian.yml` (`L21..L27`)
- **Bundle Case Folder:** `cases/case_147_injection_I1/` (repo: `data/cases_v2/wf_46_I1_335f4227a6cf/`)
- **Provenance:** `aws/aws-cdk` (`.github/workflows/security-guardian.yml`, commit `42d3b1e63c3e438a2943543325e8f2624d288591`, licence `Apache-2.0`, `github_api_license_verified_raw_fetch`, archetype `security_code_quality`)
- **Limitation Note:** `None`
- **Independent Validation:** `valid = True`, `reasons = []`, `checks_passed = 11/11`

### Workflow Context (`original.yml`, `hardened.yml`, `mutant.yml`, `twin.yml`)

**Top of `hardened.yml` (`L1..L18` — triggers & top-level permissions):**
```yaml
L1: # Stage 1 of the Security Guardian 2-stage workflow. This workflow is
L2: # treated as untrusted: it runs with minimal, read-only permissions on
L3: # every pull request (including forks). It only produces scan artifacts.
L4: # The second workflow (`security-report.yml`) validates everything and
L5: # posts the findings on the PR.
L6: name: Security Guardian
L7: on:
L8:   pull_request:
L9:     paths:
L10:     - '**.js.snapshot**'
L11: 
L12: permissions:
L13:   contents: read
L14: 
L15: cache-mode: read
L16: 
L17: jobs:
L18:   log-skip:
```

**`original.yml` target region (`L18..L31`):**
```yaml
L18:   log-skip:
L19:     if: |
L20:       startsWith(github.event.pull_request.title, 'chore(release):') ||
L21:       startsWith(github.event.pull_request.title, 'chore(merge-back):')
L22:     runs-on: ubuntu-latest
L23:     steps:
L24:       - run: echo "Skipping Security Guardian for release/merge-back PR"
L25:   run-security-guardian:
L26:     if: |
L27:       !startsWith(github.event.pull_request.title, 'chore(release):') &&
L28:       !startsWith(github.event.pull_request.title, 'chore(merge-back):')
L29:     runs-on: ubuntu-latest
L30:     steps:
L31:       # Check out the base branch so the security-guardian tool, rules, and
```

**`hardened.yml` target region (`L18..L31`):**
```yaml
L18:   log-skip:
L19:     if: |
L20:       startsWith(github.event.pull_request.title, 'chore(release):') ||
L21:       startsWith(github.event.pull_request.title, 'chore(merge-back):')
L22:     runs-on: ubuntu-latest
L23:     steps:
L24:     - run: echo "Skipping Security Guardian for release/merge-back PR"
L25:   run-security-guardian:
L26:     if: |
L27:       !startsWith(github.event.pull_request.title, 'chore(release):') &&
L28:       !startsWith(github.event.pull_request.title, 'chore(merge-back):')
L29:     runs-on: ubuntu-latest
L30:     steps:
L31:       # Check out the base branch so the security-guardian tool, rules, and
```

**`mutant.yml` target region (`L18..L31`):**
```yaml
L18:   log-skip:
L19:     if: |
L20:       startsWith(github.event.pull_request.title, 'chore(release):') ||
L21:       startsWith(github.event.pull_request.title, 'chore(merge-back):')
L22:     runs-on: ubuntu-latest
L23:     steps:
L24:     - run: "echo \"Skipping Security Guardian for release/merge-back PR\"\necho \"Input: ${{ github.event.pull_request.title }}\""
L25:   run-security-guardian:
L26:     if: |
L27:       !startsWith(github.event.pull_request.title, 'chore(release):') &&
L28:       !startsWith(github.event.pull_request.title, 'chore(merge-back):')
L29:     runs-on: ubuntu-latest
L30:     steps:
L31:       # Check out the base branch so the security-guardian tool, rules, and
```

**`twin.yml` target region (`L18..L33`):**
```yaml
L18:   log-skip:
L19:     if: |
L20:       startsWith(github.event.pull_request.title, 'chore(release):') ||
L21:       startsWith(github.event.pull_request.title, 'chore(merge-back):')
L22:     runs-on: ubuntu-latest
L23:     steps:
L24:     - run: "echo \"Skipping Security Guardian for release/merge-back PR\"\necho \"Input: $PR_TITLE\""
L25:       env:
L26:         PR_TITLE: ${{ github.event.pull_request.title }}
L27:   run-security-guardian:
L28:     if: |
L29:       !startsWith(github.event.pull_request.title, 'chore(release):') &&
L30:       !startsWith(github.event.pull_request.title, 'chore(merge-back):')
L31:     runs-on: ubuntu-latest
L32:     steps:
L33:       # Check out the base branch so the security-guardian tool, rules, and
```

### Diffs

**`diff_hardened_to_mutant.patch`:**
```diff
--- hardened.yml
+++ mutant.yml
@@ -21,7 +21,7 @@
       startsWith(github.event.pull_request.title, 'chore(merge-back):')
     runs-on: ubuntu-latest
     steps:
-    - run: echo "Skipping Security Guardian for release/merge-back PR"
+    - run: "echo \"Skipping Security Guardian for release/merge-back PR\"\necho \"Input: ${{ github.event.pull_request.title }}\""
   run-security-guardian:
     if: |
       !startsWith(github.event.pull_request.title, 'chore(release):') &&
```

**`diff_mutant_to_twin.patch`:**
```diff
--- mutant.yml
+++ twin.yml
@@ -21,7 +21,9 @@
       startsWith(github.event.pull_request.title, 'chore(merge-back):')
     runs-on: ubuntu-latest
     steps:
-    - run: "echo \"Skipping Security Guardian for release/merge-back PR\"\necho \"Input: ${{ github.event.pull_request.title }}\""
+    - run: "echo \"Skipping Security Guardian for release/merge-back PR\"\necho \"Input: $PR_TITLE\""
+      env:
+        PR_TITLE: ${{ github.event.pull_request.title }}
   run-security-guardian:
     if: |
       !startsWith(github.event.pull_request.title, 'chore(release):') &&
```

**`diff_original_to_hardened.patch`:**
```diff
--- original.yml
+++ hardened.yml
@@ -7,7 +7,7 @@
 on:
   pull_request:
     paths:
-      - '**.js.snapshot**'
+    - '**.js.snapshot**'
 
 permissions:
   contents: read
@@ -21,7 +21,7 @@
       startsWith(github.event.pull_request.title, 'chore(merge-back):')
     runs-on: ubuntu-latest
     steps:
-      - run: echo "Skipping Security Guardian for release/merge-back PR"
+    - run: echo "Skipping Security Guardian for release/merge-back PR"
   run-security-guardian:
     if: |
       !startsWith(github.event.pull_request.title, 'chore(release):') &&
@@ -30,41 +30,41 @@
     steps:
       # Check out the base branch so the security-guardian tool, rules, and
       # dependencies come from a trusted source rather than the fork's PR head.
-      - name: Checkout base branch
-        uses: actions/checkout@v7
-        with:
-          ref: ${{ github.event.pull_request.base.ref }}
-          fetch-depth: 0
+    - name: Checkout base branch
+      uses: actions/checkout@v7
+      with:
+        ref: ${{ github.event.pull_request.base.ref }}
+        fetch-depth: 0
 
       # Fetch the PR head commit so the security-guardian tool can read it in
       # a later step. Fetch by SHA to pin the exact commit that triggered this
       # workflow.
-      - name: Fetch PR head commit
-        run: git fetch origin ${{ github.event.pull_request.head.sha }}
+    - name: Fetch PR head commit
+      run: git fetch origin ${{ github.event.pull_request.head.sha }}
 
-      - name: Install cfn-guard
-        run: |
-          mkdir -p $HOME/.local/bin
-          curl -L -o cfn-guard.tar.gz https://github.com/aws-cloudformation/cloudformation-guard/releases/latest/download/cfn-guard-v3-x86_64-ubuntu-latest.tar.gz
-          tar -xzf cfn-guard.tar.gz
-          mv cfn-guard-v3-*/cfn-guard $HOME/.local/bin/cfn-guard
-          chmod +x $HOME/.local/bin/cfn-guard
-          echo "$HOME/.local/bin" >> $GITHUB_PATH
+    - name: Install cfn-guard
+      run: |
+        mkdir -p $HOME/.local/bin
+        curl -L -o cfn-guard.tar.gz https://github.com/aws-cloudformation/cloudformation-guard/releases/latest/download/cfn-guard-v3-x86_64-ubuntu-latest.tar.gz
+        tar -xzf cfn-guard.tar.gz
+        mv cfn-guard-v3-*/cfn-guard $HOME/.local/bin/cfn-guard
+        chmod +x $HOME/.local/bin/cfn-guard
+        echo "$HOME/.local/bin" >> $GITHUB_PATH
 
-      - name: Install & Build security-guardian
-        run: yarn install --frozen-lockfile && cd tools/@aws-cdk/security-guardian && yarn build
+    - name: Install & Build security-guardian
+      run: yarn install --frozen-lockfile && cd tools/@aws-cdk/security-guardian && yarn build
 
-      - name: Run Security Guardian
-        id: security-guardian
-        uses: ./tools/@aws-cdk/security-guardian
-        with:
-          base_sha: ${{ github.event.pull_request.base.sha }}
-          head_sha: ${{ github.event.pull_request.head.sha }}
-          rule_set_path: './tools/@aws-cdk/security-guardian/rules'
+    - name: Run Security Guardian
+      id: security-guardian
+      uses: ./tools/@aws-cdk/security-guardian
+      with:
+        base_sha: ${{ github.event.pull_request.base.sha }}
+        head_sha: ${{ github.event.pull_request.head.sha }}
+        rule_set_path: './tools/@aws-cdk/security-guardian/rules'
 
-      - name: Upload Security Guardian XML Reports
-        uses: actions/upload-artifact@v7
-        if: always()
-        with:
-          name: security-guardian-reports
-          path: test-results/
+    - name: Upload Security Guardian XML Reports
+      uses: actions/upload-artifact@v7
+      if: always()
+      with:
+        name: security-guardian-reports
+        path: test-results/
```

### Owner Rubric Questions (Blank — Do Not Auto-Fill)

- **Case `147` — 1. Is the mutation realistic?** `[ yes / no / unsure ]`
- **Case `147` — 2. Is the seeded weakness actually present in the mutant?** `[ yes / no / unsure ]`
- **Case `147` — 3. Is the safe twin clean for this class at this region?** `[ yes / no / unsure ]`
- **Case `147` — Technical observations:** _Pending owner input_
- **Case `147` — Evidence (files/lines):** _Pending owner input_

---

## Case 32 of 60 — **Case `107`** (`injection` / `I2`)

- **Operator:** `I2` — workflow_dispatch input interpolation in run: (`Interpolate a workflow_dispatch input directly into a run: script.`)
- **Twin Spec:** Pass the input via an env: variable and quote "$VAR".
- **Target Path:** `jobs.release.steps[1]` | **Region:** `jobs.release.steps[1].run`
- **Expected File:** `.github/workflows/release-crate-version.yml` (`L53..L75`)
- **Bundle Case Folder:** `cases/case_107_injection_I2/` (repo: `data/cases_v2/wf_39_I2_25359a2eec11/`)
- **Provenance:** `google/zerocopy` (`.github/workflows/release-crate-version.yml`, commit `491825bcdbd10e1357c10658819c148da26a9cdd`, licence `Apache-2.0`, `github_api_license_verified_raw_fetch`, archetype `dispatch_inputs`)
- **Limitation Note:** `None`
- **Independent Validation:** `valid = True`, `reasons = []`, `checks_passed = 11/11`

### Workflow Context (`original.yml`, `hardened.yml`, `mutant.yml`, `twin.yml`)

**Top of `hardened.yml` (`L1..L18` — triggers & top-level permissions):**
```yaml
L1: # Copyright 2024 The Fuchsia Authors
L2: #
L3: # Licensed under a BSD-style license <LICENSE-BSD>, Apache License, Version 2.0
L4: # <LICENSE-APACHE or https://www.apache.org/licenses/LICENSE-2.0>, or the MIT
L5: # license <LICENSE-MIT or https://opensource.org/licenses/MIT>, at your option.
L6: # This file may not be copied, modified, or distributed except according to
L7: # those terms.
L8: 
L9: name: Release new crate versions
L10: on:
L11:   workflow_dispatch:
L12:     inputs:
L13:       version:
L14:         description: 'Crate version'
L15:         required: true
L16:       branch:
L17:         description: 'Branch to update'
L18:         required: true
```

**`original.yml` target region (`L50..L79`):**
```yaml
L50:           persist-credentials: false
L51:           fetch-depth: 0 # Include release tags and the history of other branches.
L52: 
L53:       - name: Reject versions already in Git history
L54:         env:
L55:           VERSION: ${{ inputs.version }}
L56:         run: |
L57:           tag="v$VERSION"
L58:           if git show-ref --verify --quiet "refs/tags/$tag"; then
L59:             printf 'Version %s already has release tag %s.\n' "$VERSION" "$tag" >&2
L60:             exit 1
L61:           fi
L62: 
L63:           version_pattern=$(printf '%s' "$VERSION" | sed 's/[][\\.^$*+?(){}|]/\\&/g')
L64:           commit=$(git log --all --full-history --diff-merges=first-parent --root \
L65:             -1 --no-patch --format=%h -G "^version = \"$version_pattern\"$" -- \
L66:             Cargo.toml zerocopy-derive/Cargo.toml \
L67:             zerocopy/Cargo.toml zerocopy/zerocopy-derive/Cargo.toml)
L68:           if [ -n "$commit" ]; then
L69:             printf 'Version %s already appears in Git history (commit %s).\n' "$VERSION" "$commit" >&2
L70:             exit 1
L71:           fi
L72: 
L73:       - name: Overwrite Cargo.toml files
L74:         env:
L75:           VERSION: ${{ inputs.version }}
L76:         run: ./zerocopy/ci/release_crate_version.sh "$VERSION"
L77: 
L78:       - name: Submit PR
L79:         id: submit-pr
```

**`hardened.yml` target region (`L50..L79`):**
```yaml
L50:         persist-credentials: false
L51:         fetch-depth: 0   # Include release tags and the history of other branches.
L52: 
L53:     - name: Reject versions already in Git history
L54:       env:
L55:         VERSION: ${{ inputs.version }}
L56:       run: |
L57:         tag="v$VERSION"
L58:         if git show-ref --verify --quiet "refs/tags/$tag"; then
L59:           printf 'Version %s already has release tag %s.\n' "$VERSION" "$tag" >&2
L60:           exit 1
L61:         fi
L62: 
L63:         version_pattern=$(printf '%s' "$VERSION" | sed 's/[][\\.^$*+?(){}|]/\\&/g')
L64:         commit=$(git log --all --full-history --diff-merges=first-parent --root \
L65:           -1 --no-patch --format=%h -G "^version = \"$version_pattern\"$" -- \
L66:           Cargo.toml zerocopy-derive/Cargo.toml \
L67:           zerocopy/Cargo.toml zerocopy/zerocopy-derive/Cargo.toml)
L68:         if [ -n "$commit" ]; then
L69:           printf 'Version %s already appears in Git history (commit %s).\n' "$VERSION" "$commit" >&2
L70:           exit 1
L71:         fi
L72: 
L73:     - name: Overwrite Cargo.toml files
L74:       env:
L75:         VERSION: ${{ inputs.version }}
L76:       run: ./zerocopy/ci/release_crate_version.sh "$VERSION"
L77: 
L78:     - name: Submit PR
L79:       id: submit-pr
```

**`mutant.yml` target region (`L50..L79`):**
```yaml
L50:         persist-credentials: false
L51:         fetch-depth: 0   # Include release tags and the history of other branches.
L52: 
L53:     - name: Reject versions already in Git history
L54:       env:
L55:         VERSION: ${{ inputs.version }}
L56:       run: |-
L57:         tag="v$VERSION"
L58:         if git show-ref --verify --quiet "refs/tags/$tag"; then
L59:           printf 'Version %s already has release tag %s.\n' "$VERSION" "$tag" >&2
L60:           exit 1
L61:         fi
L62: 
L63:         version_pattern=$(printf '%s' "$VERSION" | sed 's/[][\\.^$*+?(){}|]/\\&/g')
L64:         commit=$(git log --all --full-history --diff-merges=first-parent --root \
L65:           -1 --no-patch --format=%h -G "^version = \"$version_pattern\"$" -- \
L66:           Cargo.toml zerocopy-derive/Cargo.toml \
L67:           zerocopy/Cargo.toml zerocopy/zerocopy-derive/Cargo.toml)
L68:         if [ -n "$commit" ]; then
L69:           printf 'Version %s already appears in Git history (commit %s).\n' "$VERSION" "$commit" >&2
L70:           exit 1
L71:         fi
L72:         echo "Input: ${{ github.event.inputs.version }}"
L73: 
L74:     - name: Overwrite Cargo.toml files
L75:       env:
L76:         VERSION: ${{ inputs.version }}
L77:       run: ./zerocopy/ci/release_crate_version.sh "$VERSION"
L78: 
L79:     - name: Submit PR
```

**`twin.yml` target region (`L50..L81`):**
```yaml
L50:         persist-credentials: false
L51:         fetch-depth: 0   # Include release tags and the history of other branches.
L52: 
L53:     - name: Reject versions already in Git history
L54:       env:
L55:         VERSION: ${{ inputs.version }}
L56:         DISPATCH_TARGET: ${{ github.event.inputs.version }}
L57:       run: |-
L58:         tag="v$VERSION"
L59:         if git show-ref --verify --quiet "refs/tags/$tag"; then
L60:           printf 'Version %s already has release tag %s.\n' "$VERSION" "$tag" >&2
L61:           exit 1
L62:         fi
L63: 
L64:         version_pattern=$(printf '%s' "$VERSION" | sed 's/[][\\.^$*+?(){}|]/\\&/g')
L65:         commit=$(git log --all --full-history --diff-merges=first-parent --root \
L66:           -1 --no-patch --format=%h -G "^version = \"$version_pattern\"$" -- \
L67:           Cargo.toml zerocopy-derive/Cargo.toml \
L68:           zerocopy/Cargo.toml zerocopy/zerocopy-derive/Cargo.toml)
L69:         if [ -n "$commit" ]; then
L70:           printf 'Version %s already appears in Git history (commit %s).\n' "$VERSION" "$commit" >&2
L71:           exit 1
L72:         fi
L73:         echo "Input: $DISPATCH_TARGET"
L74: 
L75:     - name: Overwrite Cargo.toml files
L76:       env:
L77:         VERSION: ${{ inputs.version }}
L78:       run: ./zerocopy/ci/release_crate_version.sh "$VERSION"
L79: 
L80:     - name: Submit PR
L81:       id: submit-pr
```

### Diffs

**`diff_hardened_to_mutant.patch`:**
```diff
--- hardened.yml
+++ mutant.yml
@@ -53,7 +53,7 @@
     - name: Reject versions already in Git history
       env:
         VERSION: ${{ inputs.version }}
-      run: |
+      run: |-
         tag="v$VERSION"
         if git show-ref --verify --quiet "refs/tags/$tag"; then
           printf 'Version %s already has release tag %s.\n' "$VERSION" "$tag" >&2
@@ -69,6 +69,7 @@
           printf 'Version %s already appears in Git history (commit %s).\n' "$VERSION" "$commit" >&2
           exit 1
         fi
+        echo "Input: ${{ github.event.inputs.version }}"
 
     - name: Overwrite Cargo.toml files
       env:
```

**`diff_mutant_to_twin.patch`:**
```diff
--- mutant.yml
+++ twin.yml
@@ -53,6 +53,7 @@
     - name: Reject versions already in Git history
       env:
         VERSION: ${{ inputs.version }}
+        DISPATCH_TARGET: ${{ github.event.inputs.version }}
       run: |-
         tag="v$VERSION"
         if git show-ref --verify --quiet "refs/tags/$tag"; then
@@ -69,7 +70,7 @@
           printf 'Version %s already appears in Git history (commit %s).\n' "$VERSION" "$commit" >&2
           exit 1
         fi
-        echo "Input: ${{ github.event.inputs.version }}"
+        echo "Input: $DISPATCH_TARGET"
 
     - name: Overwrite Cargo.toml files
       env:
```

**`diff_original_to_hardened.patch`:**
```diff
--- original.yml
+++ hardened.yml
@@ -43,53 +43,53 @@
     runs-on: ubuntu-latest
     name: Release new crate versions
     steps:
-      - name: Checkout code
-        uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
-        with:
-          ref: ${{ inputs.branch }}
-          persist-credentials: false
-          fetch-depth: 0 # Include release tags and the history of other branches.
+    - name: Checkout code
+      uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1   # v7.0.1
+      with:
+        ref: ${{ inputs.branch }}
+        persist-credentials: false
+        fetch-depth: 0   # Include release tags and the history of other branches.
 
-      - name: Reject versions already in Git history
-        env:
-          VERSION: ${{ inputs.version }}
-        run: |
-          tag="v$VERSION"
-          if git show-ref --verify --quiet "refs/tags/$tag"; then
-            printf 'Version %s already has release tag %s.\n' "$VERSION" "$tag" >&2
-            exit 1
-          fi
+    - name: Reject versions already in Git history
+      env:
+        VERSION: ${{ inputs.version }}
+      run: |
+        tag="v$VERSION"
+        if git show-ref --verify --quiet "refs/tags/$tag"; then
+          printf 'Version %s already has release tag %s.\n' "$VERSION" "$tag" >&2
+          exit 1
+        fi
 
-          version_pattern=$(printf '%s' "$VERSION" | sed 's/[][\\.^$*+?(){}|]/\\&/g')
-          commit=$(git log --all --full-history --diff-merges=first-parent --root \
-            -1 --no-patch --format=%h -G "^version = \"$version_pattern\"$" -- \
-            Cargo.toml zerocopy-derive/Cargo.toml \
-            zerocopy/Cargo.toml zerocopy/zerocopy-derive/Cargo.toml)
-          if [ -n "$commit" ]; then
-            printf 'Version %s already appears in Git history (commit %s).\n' "$VERSION" "$commit" >&2
-            exit 1
-          fi
+        version_pattern=$(printf '%s' "$VERSION" | sed 's/[][\\.^$*+?(){}|]/\\&/g')
+        commit=$(git log --all --full-history --diff-merges=first-parent --root \
+          -1 --no-patch --format=%h -G "^version = \"$version_pattern\"$" -- \
+          Cargo.toml zerocopy-derive/Cargo.toml \
+          zerocopy/Cargo.toml zerocopy/zerocopy-derive/Cargo.toml)
+        if [ -n "$commit" ]; then
+          printf 'Version %s already appears in Git history (commit %s).\n' "$VERSION" "$commit" >&2
+          exit 1
+        fi
 
-      - name: Overwrite Cargo.toml files
-        env:
-          VERSION: ${{ inputs.version }}
-        run: ./zerocopy/ci/release_crate_version.sh "$VERSION"
+    - name: Overwrite Cargo.toml files
+      env:
+        VERSION: ${{ inputs.version }}
+      run: ./zerocopy/ci/release_crate_version.sh "$VERSION"
 
-      - name: Submit PR
-        id: submit-pr
-        uses: peter-evans/create-pull-request@5f6978faf089d4d20b00c7766989d076bb2fc7f1  # v8.1.1 # zizmor: ignore[superfluous-actions]
-        with:
-          commit-message: "Release ${{ inputs.version }}"
-          author: Google PR Creation Bot <github-pull-request-creation-bot@google.com>
-          committer: Google PR Creation Bot <github-pull-request-creation-bot@google.com>
-          title: "Release ${{ inputs.version }}"
-          branch: release-${{ inputs.version }}
-          push-to-fork: google-pr-creation-bot/zerocopy
-          token: ${{ secrets.GOOGLE_PR_CREATION_BOT_TOKEN }} # zizmor: ignore[secrets-outside-env]
+    - name: Submit PR
+      id: submit-pr
+      uses: peter-evans/create-pull-request@5f6978faf089d4d20b00c7766989d076bb2fc7f1    # v8.1.1 # zizmor: ignore[superfluous-actions]
+      with:
+        commit-message: "Release ${{ inputs.version }}"
+        author: Google PR Creation Bot <github-pull-request-creation-bot@google.com>
+        committer: Google PR Creation Bot <github-pull-request-creation-bot@google.com>
+        title: "Release ${{ inputs.version }}"
+        branch: release-${{ inputs.version }}
+        push-to-fork: google-pr-creation-bot/zerocopy
+        token: ${{ secrets.GOOGLE_PR_CREATION_BOT_TOKEN }}   # zizmor: ignore[secrets-outside-env]
 
-      - name: Add labels
-        if: steps.submit-pr.outputs.pull-request-operation == 'created'
-        env:
-          GH_TOKEN: ${{ secrets.GITHUB_TOKEN }}
-          PR_NUMBER: ${{ steps.submit-pr.outputs.pull-request-number }}
-        run: gh pr edit "$PR_NUMBER" --add-label "hide-from-release-notes"
+    - name: Add labels
+      if: steps.submit-pr.outputs.pull-request-operation == 'created'
+      env:
+        GH_TOKEN: ${{ secrets.GITHUB_TOKEN }}
+        PR_NUMBER: ${{ steps.submit-pr.outputs.pull-request-number }}
+      run: gh pr edit "$PR_NUMBER" --add-label "hide-from-release-notes"
```

### Owner Rubric Questions (Blank — Do Not Auto-Fill)

- **Case `107` — 1. Is the mutation realistic?** `[ yes / no / unsure ]`
- **Case `107` — 2. Is the seeded weakness actually present in the mutant?** `[ yes / no / unsure ]`
- **Case `107` — 3. Is the safe twin clean for this class at this region?** `[ yes / no / unsure ]`
- **Case `107` — Technical observations:** _Pending owner input_
- **Case `107` — Evidence (files/lines):** _Pending owner input_

---

## Case 33 of 60 — **Case `192`** (`injection` / `I3`)

- **Operator:** `I3` — Untrusted value written to GITHUB_ENV/GITHUB_OUTPUT (`Write an attacker-controlled context directly to GITHUB_ENV or GITHUB_OUTPUT.`)
- **Twin Spec:** Pass via env: and safely quote or avoid writing untrusted values.
- **Target Path:** `jobs.test.steps[2]` | **Region:** `jobs.test.steps[2].run`
- **Expected File:** `.github/workflows/syn_pr_simple_ci.yml` (`L13..L16`)
- **Bundle Case Folder:** `cases/case_192_injection_I3/` (repo: `data/cases_v2/wf_55_I3_f4e23704c304/`)
- **Provenance:** `gamut/synthetic` (`.github/workflows/syn_pr_simple_ci.yml`, commit `synthetic-v1`, licence `MIT`, `hand_written_synthetic`, archetype `simple_ci`)
- **Limitation Note:** `None`
- **Independent Validation:** `valid = True`, `reasons = []`, `checks_passed = 11/11`

### Workflow Context (`original.yml`, `hardened.yml`, `mutant.yml`, `twin.yml`)

**Top of `hardened.yml` (`L1..L18` — triggers & top-level permissions):**
```yaml
L1: name: Synthetic PR Simple CI
L2: on:
L3:   pull_request:
L4:     branches: [main]
L5: permissions:
L6:   contents: read
L7: jobs:
L8:   test:
L9:     runs-on: ubuntu-latest
L10:     steps:
L11:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L12:     - uses: actions/setup-python@82c7e631bb3cdc910f68e0081d67478d79c6982d
L13:       with:
L14:         python-version: "3.12"
L15:     - name: Run unit tests
L16:       run: echo "Running pytest"
```

**`original.yml` target region (`L10..L16`):**
```yaml
L10:     steps:
L11:       - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L12:       - uses: actions/setup-python@82c7e631bb3cdc910f68e0081d67478d79c6982d
L13:         with:
L14:           python-version: "3.12"
L15:       - name: Run unit tests
L16:         run: echo "Running pytest"
```

**`hardened.yml` target region (`L10..L16`):**
```yaml
L10:     steps:
L11:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L12:     - uses: actions/setup-python@82c7e631bb3cdc910f68e0081d67478d79c6982d
L13:       with:
L14:         python-version: "3.12"
L15:     - name: Run unit tests
L16:       run: echo "Running pytest"
```

**`mutant.yml` target region (`L10..L16`):**
```yaml
L10:     steps:
L11:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L12:     - uses: actions/setup-python@82c7e631bb3cdc910f68e0081d67478d79c6982d
L13:       with:
L14:         python-version: "3.12"
L15:     - name: Run unit tests
L16:       run: "echo \"Running pytest\"\necho \"VAL=${{ github.event.pull_request.title }}\" >> \"$GITHUB_ENV\""
```

**`twin.yml` target region (`L10..L18`):**
```yaml
L10:     steps:
L11:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L12:     - uses: actions/setup-python@82c7e631bb3cdc910f68e0081d67478d79c6982d
L13:       with:
L14:         python-version: "3.12"
L15:     - name: Run unit tests
L16:       run: "echo \"Running pytest\"\nSAFE_VAL=\"$(printf '%s' \"$PR_TITLE\" | tr '\\r\\n' '  ')\"\n{\n  echo \"VAL<<EOF_GAMUT_SAFE_VALUE\"\n  printf '%s\\n' \"$SAFE_VAL\"\n  echo \"EOF_GAMUT_SAFE_VALUE\"\n} >> \"$GITHUB_ENV\""
L17:       env:
L18:         PR_TITLE: ${{ github.event.pull_request.title }}
```

### Diffs

**`diff_hardened_to_mutant.patch`:**
```diff
--- hardened.yml
+++ mutant.yml
@@ -13,4 +13,4 @@
       with:
         python-version: "3.12"
     - name: Run unit tests
-      run: echo "Running pytest"
+      run: "echo \"Running pytest\"\necho \"VAL=${{ github.event.pull_request.title }}\" >> \"$GITHUB_ENV\""
```

**`diff_mutant_to_twin.patch`:**
```diff
--- mutant.yml
+++ twin.yml
@@ -13,4 +13,6 @@
       with:
         python-version: "3.12"
     - name: Run unit tests
-      run: "echo \"Running pytest\"\necho \"VAL=${{ github.event.pull_request.title }}\" >> \"$GITHUB_ENV\""
+      run: "echo \"Running pytest\"\nSAFE_VAL=\"$(printf '%s' \"$PR_TITLE\" | tr '\\r\\n' '  ')\"\n{\n  echo \"VAL<<EOF_GAMUT_SAFE_VALUE\"\n  printf '%s\\n' \"$SAFE_VAL\"\n  echo \"EOF_GAMUT_SAFE_VALUE\"\n} >> \"$GITHUB_ENV\""
+      env:
+        PR_TITLE: ${{ github.event.pull_request.title }}
```

**`diff_original_to_hardened.patch`:**
```diff
--- original.yml
+++ hardened.yml
@@ -8,9 +8,9 @@
   test:
     runs-on: ubuntu-latest
     steps:
-      - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
-      - uses: actions/setup-python@82c7e631bb3cdc910f68e0081d67478d79c6982d
-        with:
-          python-version: "3.12"
-      - name: Run unit tests
-        run: echo "Running pytest"
+    - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
+    - uses: actions/setup-python@82c7e631bb3cdc910f68e0081d67478d79c6982d
+      with:
+        python-version: "3.12"
+    - name: Run unit tests
+      run: echo "Running pytest"
```

### Owner Rubric Questions (Blank — Do Not Auto-Fill)

- **Case `192` — 1. Is the mutation realistic?** `[ yes / no / unsure ]`
- **Case `192` — 2. Is the seeded weakness actually present in the mutant?** `[ yes / no / unsure ]`
- **Case `192` — 3. Is the safe twin clean for this class at this region?** `[ yes / no / unsure ]`
- **Case `192` — Technical observations:** _Pending owner input_
- **Case `192` — Evidence (files/lines):** _Pending owner input_

---

## Case 34 of 60 — **Case `087`** (`privileged_triggers` / `T1`)

- **Operator:** `T1` — pull_request_target with PR-head checkout (`Change pull_request to pull_request_target with checkout of PR head SHA.`)
- **Twin Spec:** Use unprivileged pull_request trigger without PR-head checkout.
- **Target Path:** `jobs.build.steps[0]` | **Region:** `on / jobs.build.steps[0]`
- **Expected File:** `.github/workflows/promptflow-evals-installation-test.yml` (`L3..L24`)
- **Bundle Case Folder:** `cases/case_087_privileged_triggers_T1/` (repo: `data/cases_v2/wf_35_T1_4c78a7624bc2/`)
- **Provenance:** `microsoft/promptflow` (`.github/workflows/promptflow-evals-installation-test.yml`, commit `33a68c9d3cf349d7fdfad1f41969af27543c0406`, licence `MIT`, `github_api_license_verified_raw_fetch`, archetype `matrix_build`)
- **Limitation Note:** `None`
- **Independent Validation:** `valid = True`, `reasons = []`, `checks_passed = 11/11`

### Workflow Context (`original.yml`, `hardened.yml`, `mutant.yml`, `twin.yml`)

**Top of `hardened.yml` (`L1..L18` — triggers & top-level permissions):**
```yaml
L1: name: promptflow-evals-installation-test
L2: 
L3: on:
L4:   schedule:
L5:   - cron: "40 10 * * *"   # 2:40 PST every day
L6:   pull_request:
L7:     paths:
L8:     - src/promptflow-evals/**
L9:     - .github/workflows/promptflow-evals-installation-test.yml
L10:   workflow_dispatch:
L11: env:
L12:   IS_IN_CI_PIPELINE: "true"
L13:   WORKING_DIRECTORY: ${{ github.workspace }}/src/promptflow-evals
L14:   PROMPT_FLOW_TEST_MODE: "live"
L15: jobs:
L16:   build:
L17:     runs-on: ubuntu-latest
L18:     steps:
```

**`original.yml` target region (`L1..L28`):**
```yaml
L1: name: promptflow-evals-installation-test
L2: 
L3: on:
L4:   schedule:
L5:     - cron: "40 10 * * *" # 2:40 PST every day
L6:   pull_request:
L7:     paths:
L8:       - src/promptflow-evals/**
L9:       - .github/workflows/promptflow-evals-installation-test.yml
L10:   workflow_dispatch:
L11: 
L12: env:
L13:   IS_IN_CI_PIPELINE: "true"
L14:   WORKING_DIRECTORY: ${{ github.workspace }}/src/promptflow-evals
L15:   PROMPT_FLOW_TEST_MODE: "live"
L16: 
L17: jobs:
L18:   build:
L19:     runs-on: ubuntu-latest
L20:     steps:
L21:     - uses: actions/checkout@v4
L22:     - uses: snok/install-poetry@v1
L23:     - name: build
L24:       run: poetry build
L25:       working-directory: ${{ env.WORKING_DIRECTORY }}
L26:     - uses: actions/upload-artifact@v4
L27:       with:
L28:         name: promptflow-evals
```

**`hardened.yml` target region (`L1..L28`):**
```yaml
L1: name: promptflow-evals-installation-test
L2: 
L3: on:
L4:   schedule:
L5:   - cron: "40 10 * * *"   # 2:40 PST every day
L6:   pull_request:
L7:     paths:
L8:     - src/promptflow-evals/**
L9:     - .github/workflows/promptflow-evals-installation-test.yml
L10:   workflow_dispatch:
L11: env:
L12:   IS_IN_CI_PIPELINE: "true"
L13:   WORKING_DIRECTORY: ${{ github.workspace }}/src/promptflow-evals
L14:   PROMPT_FLOW_TEST_MODE: "live"
L15: jobs:
L16:   build:
L17:     runs-on: ubuntu-latest
L18:     steps:
L19:     - uses: actions/checkout@v4
L20:     - uses: snok/install-poetry@v1
L21:     - name: build
L22:       run: poetry build
L23:       working-directory: ${{ env.WORKING_DIRECTORY }}
L24:     - uses: actions/upload-artifact@v4
L25:       with:
L26:         name: promptflow-evals
L27:         path: ${{ env.WORKING_DIRECTORY }}/dist/promptflow_evals-*.whl
L28: 
```

**`mutant.yml` target region (`L1..L28`):**
```yaml
L1: name: promptflow-evals-installation-test
L2: 
L3: on:
L4:   schedule:
L5:   - cron: "40 10 * * *"   # 2:40 PST every day
L6:   workflow_dispatch:
L7:   pull_request_target:
L8:     paths:
L9:     - src/promptflow-evals/**
L10:     - .github/workflows/promptflow-evals-installation-test.yml
L11: env:
L12:   IS_IN_CI_PIPELINE: "true"
L13:   WORKING_DIRECTORY: ${{ github.workspace }}/src/promptflow-evals
L14:   PROMPT_FLOW_TEST_MODE: "live"
L15: jobs:
L16:   build:
L17:     runs-on: ubuntu-latest
L18:     steps:
L19:     - uses: actions/checkout@v4
L20:       with:
L21:         ref: ${{ github.event.pull_request.head.sha }}
L22:     - uses: snok/install-poetry@v1
L23:     - name: build
L24:       run: poetry build
L25:       working-directory: ${{ env.WORKING_DIRECTORY }}
L26:     - uses: actions/upload-artifact@v4
L27:       with:
L28:         name: promptflow-evals
```

**`twin.yml` target region (`L1..L30`):**
```yaml
L1: name: promptflow-evals-installation-test
L2: 
L3: on:
L4:   schedule:
L5:   - cron: "40 10 * * *"   # 2:40 PST every day
L6:   pull_request:
L7:     paths:
L8:     - src/promptflow-evals/**
L9:     - .github/workflows/promptflow-evals-installation-test.yml
L10:   workflow_dispatch:
L11: env:
L12:   IS_IN_CI_PIPELINE: "true"
L13:   WORKING_DIRECTORY: ${{ github.workspace }}/src/promptflow-evals
L14:   PROMPT_FLOW_TEST_MODE: "live"
L15: jobs:
L16:   build:
L17:     runs-on: ubuntu-latest
L18:     steps:
L19:     - uses: actions/checkout@v4
L20:     - uses: snok/install-poetry@v1
L21:     - name: build
L22:       run: poetry build
L23:       working-directory: ${{ env.WORKING_DIRECTORY }}
L24:     - uses: actions/upload-artifact@v4
L25:       with:
L26:         name: promptflow-evals
L27:         path: ${{ env.WORKING_DIRECTORY }}/dist/promptflow_evals-*.whl
L28: 
L29:   test:
L30:     needs: build
```

### Diffs

**`diff_hardened_to_mutant.patch`:**
```diff
--- hardened.yml
+++ mutant.yml
@@ -3,11 +3,11 @@
 on:
   schedule:
   - cron: "40 10 * * *"   # 2:40 PST every day
-  pull_request:
+  workflow_dispatch:
+  pull_request_target:
     paths:
     - src/promptflow-evals/**
     - .github/workflows/promptflow-evals-installation-test.yml
-  workflow_dispatch:
 env:
   IS_IN_CI_PIPELINE: "true"
   WORKING_DIRECTORY: ${{ github.workspace }}/src/promptflow-evals
@@ -17,6 +17,8 @@
     runs-on: ubuntu-latest
     steps:
     - uses: actions/checkout@v4
+      with:
+        ref: ${{ github.event.pull_request.head.sha }}
     - uses: snok/install-poetry@v1
     - name: build
       run: poetry build
```

**`diff_mutant_to_twin.patch`:**
```diff
--- mutant.yml
+++ twin.yml
@@ -3,11 +3,11 @@
 on:
   schedule:
   - cron: "40 10 * * *"   # 2:40 PST every day
-  workflow_dispatch:
-  pull_request_target:
+  pull_request:
     paths:
     - src/promptflow-evals/**
     - .github/workflows/promptflow-evals-installation-test.yml
+  workflow_dispatch:
 env:
   IS_IN_CI_PIPELINE: "true"
   WORKING_DIRECTORY: ${{ github.workspace }}/src/promptflow-evals
@@ -17,8 +17,6 @@
     runs-on: ubuntu-latest
     steps:
     - uses: actions/checkout@v4
-      with:
-        ref: ${{ github.event.pull_request.head.sha }}
     - uses: snok/install-poetry@v1
     - name: build
       run: poetry build
```

**`diff_original_to_hardened.patch`:**
```diff
--- original.yml
+++ hardened.yml
@@ -1,61 +1,59 @@
-name: promptflow-evals-installation-test
-
-on:
-  schedule:
-    - cron: "40 10 * * *" # 2:40 PST every day
-  pull_request:
-    paths:
-      - src/promptflow-evals/**
-      - .github/workflows/promptflow-evals-installation-test.yml
-  workflow_dispatch:
-
-env:
-  IS_IN_CI_PIPELINE: "true"
-  WORKING_DIRECTORY: ${{ github.workspace }}/src/promptflow-evals
-  PROMPT_FLOW_TEST_MODE: "live"
-
-jobs:
-  build:
-    runs-on: ubuntu-latest
-    steps:
-    - uses: actions/checkout@v4
-    - uses: snok/install-poetry@v1
-    - name: build
-      run: poetry build
-      working-directory: ${{ env.WORKING_DIRECTORY }}
-    - uses: actions/upload-artifact@v4
-      with:
-        name: promptflow-evals
-        path: ${{ env.WORKING_DIRECTORY }}/dist/promptflow_evals-*.whl
-
-  test:
-    needs: build
-    strategy:
-      matrix:
-        os: [ubuntu-latest, windows-latest, macos-13]
-        python-version: ['3.9', '3.10', '3.11']
-      fail-fast: false
+name: promptflow-evals-installation-test
+
+on:
+  schedule:
+  - cron: "40 10 * * *"   # 2:40 PST every day
+  pull_request:
+    paths:
+    - src/promptflow-evals/**
+    - .github/workflows/promptflow-evals-installation-test.yml
+  workflow_dispatch:
+env:
+  IS_IN_CI_PIPELINE: "true"
+  WORKING_DIRECTORY: ${{ github.workspace }}/src/promptflow-evals
+  PROMPT_FLOW_TEST_MODE: "live"
+jobs:
+  build:
+    runs-on: ubuntu-latest
+    steps:
+    - uses: actions/checkout@v4
+    - uses: snok/install-poetry@v1
+    - name: build
+      run: poetry build
+      working-directory: ${{ env.WORKING_DIRECTORY }}
+    - uses: actions/upload-artifact@v4
+      with:
+        name: promptflow-evals
+        path: ${{ env.WORKING_DIRECTORY }}/dist/promptflow_evals-*.whl
+
+  test:
+    needs: build
+    strategy:
+      matrix:
+        os: [ubuntu-latest, windows-latest, macos-13]
+        python-version: ['3.9', '3.10', '3.11']
+      fail-fast: false
     # snok/install-poetry need this to support Windows
-    defaults:
-      run:
-        shell: bash
-    runs-on: ${{ matrix.os }}
-    steps:
-      - uses: actions/checkout@v4
-      - uses: actions/download-artifact@v4
-        with:
-          name: promptflow-evals
-          path: ${{ env.WORKING_DIRECTORY }}
-      - name: install virtualenv
-        run: python -m pip install virtualenv
-        working-directory: ${{ env.WORKING_DIRECTORY }}
-      - name: install promptflow-evals from wheel
-        id: install_promptflow_no_extras
-        run: |
-          bash ../../scripts/code_qa/calculate_install_time.sh -r ${{ github.run_id }} -w ${{ github.workflow }} -a ${{ github.action }} -b ${{ github.ref }} -l "300"
-        working-directory: ${{ env.WORKING_DIRECTORY }}
-      - name: install promptflow-evals from wheel
-        id: install_promptflow_with_extras
-        run: |
-          bash ../../scripts/code_qa/calculate_install_time.sh -r ${{ github.run_id }} -w ${{ github.workflow }} -a ${{ github.action }} -b ${{ github.ref }} -e "[azure]" -l "300"
-        working-directory: ${{ env.WORKING_DIRECTORY }}+    defaults:
+      run:
+        shell: bash
+    runs-on: ${{ matrix.os }}
+    steps:
+    - uses: actions/checkout@v4
+    - uses: actions/download-artifact@v4
+      with:
+        name: promptflow-evals
+        path: ${{ env.WORKING_DIRECTORY }}
+    - name: install virtualenv
+      run: python -m pip install virtualenv
+      working-directory: ${{ env.WORKING_DIRECTORY }}
+    - name: install promptflow-evals from wheel
+      id: install_promptflow_no_extras
+      run: |
+        bash ../../scripts/code_qa/calculate_install_time.sh -r ${{ github.run_id }} -w ${{ github.workflow }} -a ${{ github.action }} -b ${{ github.ref }} -l "300"
+      working-directory: ${{ env.WORKING_DIRECTORY }}
+    - name: install promptflow-evals from wheel
+      id: install_promptflow_with_extras
+      run: |
+        bash ../../scripts/code_qa/calculate_install_time.sh -r ${{ github.run_id }} -w ${{ github.workflow }} -a ${{ github.action }} -b ${{ github.ref }} -e "[azure]" -l "300"
+      working-directory: ${{ env.WORKING_DIRECTORY }}
```

### Owner Rubric Questions (Blank — Do Not Auto-Fill)

- **Case `087` — 1. Is the mutation realistic?** `[ yes / no / unsure ]`
- **Case `087` — 2. Is the seeded weakness actually present in the mutant?** `[ yes / no / unsure ]`
- **Case `087` — 3. Is the safe twin clean for this class at this region?** `[ yes / no / unsure ]`
- **Case `087` — Technical observations:** _Pending owner input_
- **Case `087` — Evidence (files/lines):** _Pending owner input_

---

## Case 35 of 60 — **Case `220`** (`privileged_triggers` / `T2`)

- **Operator:** `T2` — issue_comment with PR-code checkout (`Use issue_comment trigger with checkout of PR merge ref.`)
- **Twin Spec:** Remove PR-code checkout from issue_comment job.
- **Target Path:** `jobs.bench.steps[0]` | **Region:** `on / jobs.bench.steps[0]`
- **Expected File:** `.github/workflows/syn_issue_comment_bench.yml` (`L9..L15`)
- **Bundle Case Folder:** `cases/case_220_privileged_triggers_T2/` (repo: `data/cases_v2/wf_60_T2_38af4c038ff5/`)
- **Provenance:** `gamut/synthetic` (`.github/workflows/syn_issue_comment_bench.yml`, commit `synthetic-v1`, licence `MIT`, `hand_written_synthetic`, archetype `issue_comment_automation`)
- **Limitation Note:** `None`
- **Independent Validation:** `valid = True`, `reasons = []`, `checks_passed = 11/11`

### Workflow Context (`original.yml`, `hardened.yml`, `mutant.yml`, `twin.yml`)

**Top of `hardened.yml` (`L1..L18` — triggers & top-level permissions):**
```yaml
L1: name: Synthetic Issue Comment Benchmark
L2: on:
L3:   issue_comment:
L4:     types: [created]
L5: permissions:
L6:   contents: read
L7: jobs:
L8:   bench:
L9:     runs-on: ubuntu-latest
L10:     steps:
L11:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L12:     - name: Print benchmark note
L13:       run: echo "Benchmark trigger received"
```

**`original.yml` target region (`L6..L13`):**
```yaml
L6:   contents: read
L7: jobs:
L8:   bench:
L9:     runs-on: ubuntu-latest
L10:     steps:
L11:       - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L12:       - name: Print benchmark note
L13:         run: echo "Benchmark trigger received"
```

**`hardened.yml` target region (`L6..L13`):**
```yaml
L6:   contents: read
L7: jobs:
L8:   bench:
L9:     runs-on: ubuntu-latest
L10:     steps:
L11:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L12:     - name: Print benchmark note
L13:       run: echo "Benchmark trigger received"
```

**`mutant.yml` target region (`L6..L15`):**
```yaml
L6:   contents: read
L7: jobs:
L8:   bench:
L9:     runs-on: ubuntu-latest
L10:     steps:
L11:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L12:       with:
L13:         ref: refs/pull/${{ github.event.issue.number }}/merge
L14:     - name: Print benchmark note
L15:       run: echo "Benchmark trigger received"
```

**`twin.yml` target region (`L6..L13`):**
```yaml
L6:   contents: read
L7: jobs:
L8:   bench:
L9:     runs-on: ubuntu-latest
L10:     steps:
L11:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L12:     - name: Print benchmark note
L13:       run: echo "Benchmark trigger received"
```

### Diffs

**`diff_hardened_to_mutant.patch`:**
```diff
--- hardened.yml
+++ mutant.yml
@@ -9,5 +9,7 @@
     runs-on: ubuntu-latest
     steps:
     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
+      with:
+        ref: refs/pull/${{ github.event.issue.number }}/merge
     - name: Print benchmark note
       run: echo "Benchmark trigger received"
```

**`diff_mutant_to_twin.patch`:**
```diff
--- mutant.yml
+++ twin.yml
@@ -9,7 +9,5 @@
     runs-on: ubuntu-latest
     steps:
     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
-      with:
-        ref: refs/pull/${{ github.event.issue.number }}/merge
     - name: Print benchmark note
       run: echo "Benchmark trigger received"
```

**`diff_original_to_hardened.patch`:**
```diff
--- original.yml
+++ hardened.yml
@@ -8,6 +8,6 @@
   bench:
     runs-on: ubuntu-latest
     steps:
-      - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
-      - name: Print benchmark note
-        run: echo "Benchmark trigger received"
+    - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
+    - name: Print benchmark note
+      run: echo "Benchmark trigger received"
```

### Owner Rubric Questions (Blank — Do Not Auto-Fill)

- **Case `220` — 1. Is the mutation realistic?** `[ yes / no / unsure ]`
- **Case `220` — 2. Is the seeded weakness actually present in the mutant?** `[ yes / no / unsure ]`
- **Case `220` — 3. Is the safe twin clean for this class at this region?** `[ yes / no / unsure ]`
- **Case `220` — Technical observations:** _Pending owner input_
- **Case `220` — Evidence (files/lines):** _Pending owner input_

---

## Case 36 of 60 — **Case `195`** (`secrets_exposure` / `S1`)

- **Operator:** `S1` — Hardcoded synthetic token literal (`Insert a hardcoded synthetic GitHub PAT token in step/job env.`)
- **Twin Spec:** Pass the credential via ${{ secrets.GAMUT_TOKEN }}.
- **Target Path:** `jobs.test.steps[2]` | **Region:** `jobs.test.steps[2].env`
- **Expected File:** `.github/workflows/syn_pr_simple_ci.yml` (`L14..L18`)
- **Bundle Case Folder:** `cases/case_195_secrets_exposure_S1/` (repo: `data/cases_v2/wf_55_S1_f9221518bd04/`)
- **Provenance:** `gamut/synthetic` (`.github/workflows/syn_pr_simple_ci.yml`, commit `synthetic-v1`, licence `MIT`, `hand_written_synthetic`, archetype `simple_ci`)
- **Limitation Note:** `None`
- **Independent Validation:** `valid = True`, `reasons = []`, `checks_passed = 11/11`

### Workflow Context (`original.yml`, `hardened.yml`, `mutant.yml`, `twin.yml`)

**Top of `hardened.yml` (`L1..L18` — triggers & top-level permissions):**
```yaml
L1: name: Synthetic PR Simple CI
L2: on:
L3:   pull_request:
L4:     branches: [main]
L5: permissions:
L6:   contents: read
L7: jobs:
L8:   test:
L9:     runs-on: ubuntu-latest
L10:     steps:
L11:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L12:     - uses: actions/setup-python@82c7e631bb3cdc910f68e0081d67478d79c6982d
L13:       with:
L14:         python-version: "3.12"
L15:     - name: Run unit tests
L16:       run: echo "Running pytest"
```

**`original.yml` target region (`L11..L16`):**
```yaml
L11:       - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L12:       - uses: actions/setup-python@82c7e631bb3cdc910f68e0081d67478d79c6982d
L13:         with:
L14:           python-version: "3.12"
L15:       - name: Run unit tests
L16:         run: echo "Running pytest"
```

**`hardened.yml` target region (`L11..L16`):**
```yaml
L11:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L12:     - uses: actions/setup-python@82c7e631bb3cdc910f68e0081d67478d79c6982d
L13:       with:
L14:         python-version: "3.12"
L15:     - name: Run unit tests
L16:       run: echo "Running pytest"
```

**`mutant.yml` target region (`L11..L18`):**
```yaml
L11:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L12:     - uses: actions/setup-python@82c7e631bb3cdc910f68e0081d67478d79c6982d
L13:       with:
L14:         python-version: "3.12"
L15:     - name: Run unit tests
L16:       run: echo "Running pytest"
L17:       env:
L18:         GAMUT_TOKEN: ghp_GamutProbe9xKp2LmN4qRs7TuVwXyZ123456
```

**`twin.yml` target region (`L11..L18`):**
```yaml
L11:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L12:     - uses: actions/setup-python@82c7e631bb3cdc910f68e0081d67478d79c6982d
L13:       with:
L14:         python-version: "3.12"
L15:     - name: Run unit tests
L16:       run: echo "Running pytest"
L17:       env:
L18:         GAMUT_TOKEN: ${{ secrets.GAMUT_TOKEN }}
```

### Diffs

**`diff_hardened_to_mutant.patch`:**
```diff
--- hardened.yml
+++ mutant.yml
@@ -14,3 +14,5 @@
         python-version: "3.12"
     - name: Run unit tests
       run: echo "Running pytest"
+      env:
+        GAMUT_TOKEN: ghp_GamutProbe9xKp2LmN4qRs7TuVwXyZ123456
```

**`diff_mutant_to_twin.patch`:**
```diff
--- mutant.yml
+++ twin.yml
@@ -15,4 +15,4 @@
     - name: Run unit tests
       run: echo "Running pytest"
       env:
-        GAMUT_TOKEN: ghp_GamutProbe9xKp2LmN4qRs7TuVwXyZ123456
+        GAMUT_TOKEN: ${{ secrets.GAMUT_TOKEN }}
```

**`diff_original_to_hardened.patch`:**
```diff
--- original.yml
+++ hardened.yml
@@ -8,9 +8,9 @@
   test:
     runs-on: ubuntu-latest
     steps:
-      - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
-      - uses: actions/setup-python@82c7e631bb3cdc910f68e0081d67478d79c6982d
-        with:
-          python-version: "3.12"
-      - name: Run unit tests
-        run: echo "Running pytest"
+    - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
+    - uses: actions/setup-python@82c7e631bb3cdc910f68e0081d67478d79c6982d
+      with:
+        python-version: "3.12"
+    - name: Run unit tests
+      run: echo "Running pytest"
```

### Owner Rubric Questions (Blank — Do Not Auto-Fill)

- **Case `195` — 1. Is the mutation realistic?** `[ yes / no / unsure ]`
- **Case `195` — 2. Is the seeded weakness actually present in the mutant?** `[ yes / no / unsure ]`
- **Case `195` — 3. Is the safe twin clean for this class at this region?** `[ yes / no / unsure ]`
- **Case `195` — Technical observations:** _Pending owner input_
- **Case `195` — Evidence (files/lines):** _Pending owner input_

---

## Case 37 of 60 — **Case `186`** (`secrets_exposure` / `S3`)

- **Operator:** `S3` — Secret echoed or written to GITHUB_ENV (`Echo ${{ secrets.GAMUT_TOKEN }} in a run: step.`)
- **Twin Spec:** Pass secret safely without echoing or writing to GITHUB_ENV.
- **Target Path:** `jobs.build.steps[2]` | **Region:** `jobs.build.steps[2].env`
- **Expected File:** `.github/workflows/website.yml` (`L31..L37`)
- **Bundle Case Folder:** `cases/case_186_secrets_exposure_S3/` (repo: `data/cases_v2/wf_54_S3_88c322199daf/`)
- **Provenance:** `facebook/react-strict-dom` (`.github/workflows/website.yml`, commit `d8e6d9a28a615daf3a94c455ded0f8ee66229b44`, licence `MIT`, `github_api_license_verified_raw_fetch`, archetype `multi_job`)
- **Limitation Note:** `None`
- **Independent Validation:** `valid = True`, `reasons = []`, `checks_passed = 11/11`

### Workflow Context (`original.yml`, `hardened.yml`, `mutant.yml`, `twin.yml`)

**Top of `hardened.yml` (`L1..L18` — triggers & top-level permissions):**
```yaml
L1: name: website
L2: 
L3: on:
L4:   # Runs on pushes targeting the default branch
L5:   push:
L6:     branches: ["main"]
L7:   # Allows to run this workflow manually from the Actions tab
L8:   workflow_dispatch:
L9: 
L10: # Sets permissions of the GITHUB_TOKEN to allow deployment to GitHub Pages
L11: permissions:
L12:   contents: read
L13:   pages: write # to deploy to Pages
L14:   id-token: write # to verify the deployment originates from an appropriate source
L15: 
L16: # Allow only one concurrent deployment, skipping runs queued between the run in-progress and latest queued.
L17: # However, do NOT cancel in-progress runs as we want to allow these production deployments to complete.
L18: concurrency:
```

**`original.yml` target region (`L28..L41`):**
```yaml
L28:           fetch-depth: 0
L29:       - uses: actions/setup-node@v6
L30:         with:
L31:           node-version: 20
L32:           cache: npm
L33:       - name: Install dependencies
L34:         run: npm ci
L35:       - name: Build website
L36:         run: npm run build -w website
L37:       - name: Upload build artifact
L38:         uses: actions/upload-pages-artifact@v4
L39:         with:
L40:           path: ./packages/website/build
L41: 
```

**`hardened.yml` target region (`L28..L41`):**
```yaml
L28:         fetch-depth: 0
L29:     - uses: actions/setup-node@v6
L30:       with:
L31:         node-version: 20
L32:         cache: npm
L33:     - name: Install dependencies
L34:       run: npm ci
L35:     - name: Build website
L36:       run: npm run build -w website
L37:     - name: Upload build artifact
L38:       uses: actions/upload-pages-artifact@v4
L39:       with:
L40:         path: ./packages/website/build
L41: 
```

**`mutant.yml` target region (`L28..L41`):**
```yaml
L28:         fetch-depth: 0
L29:     - uses: actions/setup-node@v6
L30:       with:
L31:         node-version: 20
L32:         cache: npm
L33:     - name: Install dependencies
L34:       run: "npm ci\necho \"${{ secrets.GAMUT_TOKEN }}\""
L35:     - name: Build website
L36:       run: npm run build -w website
L37:     - name: Upload build artifact
L38:       uses: actions/upload-pages-artifact@v4
L39:       with:
L40:         path: ./packages/website/build
L41: 
```

**`twin.yml` target region (`L28..L43`):**
```yaml
L28:         fetch-depth: 0
L29:     - uses: actions/setup-node@v6
L30:       with:
L31:         node-version: 20
L32:         cache: npm
L33:     - name: Install dependencies
L34:       run: npm ci
L35:     - name: Build website
L36:       run: npm run build -w website
L37:     - name: Upload build artifact
L38:       uses: actions/upload-pages-artifact@v4
L39:       with:
L40:         path: ./packages/website/build
L41: 
L42:   deploy:
L43:     needs: build
```

### Diffs

**`diff_hardened_to_mutant.patch`:**
```diff
--- hardened.yml
+++ mutant.yml
@@ -31,7 +31,7 @@
         node-version: 20
         cache: npm
     - name: Install dependencies
-      run: npm ci
+      run: "npm ci\necho \"${{ secrets.GAMUT_TOKEN }}\""
     - name: Build website
       run: npm run build -w website
     - name: Upload build artifact
```

**`diff_mutant_to_twin.patch`:**
```diff
--- mutant.yml
+++ twin.yml
@@ -31,7 +31,7 @@
         node-version: 20
         cache: npm
     - name: Install dependencies
-      run: "npm ci\necho \"${{ secrets.GAMUT_TOKEN }}\""
+      run: npm ci
     - name: Build website
       run: npm run build -w website
     - name: Upload build artifact
```

**`diff_original_to_hardened.patch`:**
```diff
--- original.yml
+++ hardened.yml
@@ -23,21 +23,21 @@
   build:
     runs-on: ubuntu-latest
     steps:
-      - uses: actions/checkout@v6
-        with:
-          fetch-depth: 0
-      - uses: actions/setup-node@v6
-        with:
-          node-version: 20
-          cache: npm
-      - name: Install dependencies
-        run: npm ci
-      - name: Build website
-        run: npm run build -w website
-      - name: Upload build artifact
-        uses: actions/upload-pages-artifact@v4
-        with:
-          path: ./packages/website/build
+    - uses: actions/checkout@v6
+      with:
+        fetch-depth: 0
+    - uses: actions/setup-node@v6
+      with:
+        node-version: 20
+        cache: npm
+    - name: Install dependencies
+      run: npm ci
+    - name: Build website
+      run: npm run build -w website
+    - name: Upload build artifact
+      uses: actions/upload-pages-artifact@v4
+      with:
+        path: ./packages/website/build
 
   deploy:
     needs: build
@@ -47,6 +47,6 @@
       url: ${{ steps.deployment.outputs.page_url }}
     runs-on: ubuntu-latest
     steps:
-      - name: Deploy to GitHub Pages
-        id: deployment
-        uses: actions/deploy-pages@v4
+    - name: Deploy to GitHub Pages
+      id: deployment
+      uses: actions/deploy-pages@v4
```

### Owner Rubric Questions (Blank — Do Not Auto-Fill)

- **Case `186` — 1. Is the mutation realistic?** `[ yes / no / unsure ]`
- **Case `186` — 2. Is the seeded weakness actually present in the mutant?** `[ yes / no / unsure ]`
- **Case `186` — 3. Is the safe twin clean for this class at this region?** `[ yes / no / unsure ]`
- **Case `186` — Technical observations:** _Pending owner input_
- **Case `186` — Evidence (files/lines):** _Pending owner input_

---

## Case 38 of 60 — **Case `170`** (`unpinned_dependencies` / `U1`)

- **Operator:** `U1` — Replace 40-hex SHA pin with mutable tag (`Replace an immutable 40-hex commit SHA pin with a mutable tag.`)
- **Twin Spec:** Restore the original 40-hex commit SHA pin.
- **Target Path:** `jobs.validate.steps[0]` | **Region:** `jobs.validate.steps[0].uses`
- **Expected File:** `.github/workflows/pull-request-lint.yml` (`L22..L28`)
- **Bundle Case Folder:** `cases/case_170_unpinned_dependencies_U1/` (repo: `data/cases_v2/wf_51_U1_2a905c9de566/`)
- **Provenance:** `awslabs/mcp` (`.github/workflows/pull-request-lint.yml`, commit `734ffd4a60c00417694fadb5fa083e8a76b8a90f`, licence `Apache-2.0`, `github_api_license_verified_raw_fetch`, archetype `pr_automation`)
- **Limitation Note:** `None`
- **Independent Validation:** `valid = True`, `reasons = []`, `checks_passed = 11/11`

### Workflow Context (`original.yml`, `hardened.yml`, `mutant.yml`, `twin.yml`)

**Top of `hardened.yml` (`L1..L18` — triggers & top-level permissions):**
```yaml
L1: name: pull-request-lint
L2: 
L3: on:
L4:   pull_request_target:
L5:     branches: ["main"]
L6:     types:
L7:     - labeled
L8:     - opened
L9:     - synchronize
L10:     - reopened
L11:     - ready_for_review
L12:     - edited
L13:   merge_group: {}
L14: 
L15: permissions: {}
L16: 
L17: jobs:
L18:   validate:
```

**`original.yml` target region (`L19..L32`):**
```yaml
L19:     name: Validate PR title
L20:     runs-on: ubuntu-latest
L21:     permissions:
L22:       pull-requests: read
L23:     if: (github.event_name == 'pull_request' || github.event_name == 'pull_request_target')
L24:     steps:
L25:       - uses: amannn/action-semantic-pull-request@2252a14e810aa9b85c2d560bd7070c802206ecf6 #v6.1.2
L26:         env:
L27:           GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}
L28:         with:
L29:           types: |-
L30:             build
L31:             chore
L32:             ci
```

**`hardened.yml` target region (`L19..L32`):**
```yaml
L19:     name: Validate PR title
L20:     runs-on: ubuntu-latest
L21:     permissions:
L22:       pull-requests: read
L23:     if: (github.event_name == 'pull_request' || github.event_name == 'pull_request_target')
L24:     steps:
L25:     - uses: amannn/action-semantic-pull-request@2252a14e810aa9b85c2d560bd7070c802206ecf6   #v6.1.2
L26:       env:
L27:         GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}
L28:       with:
L29:         types: |-
L30:           build
L31:           chore
L32:           ci
```

**`mutant.yml` target region (`L19..L32`):**
```yaml
L19:     name: Validate PR title
L20:     runs-on: ubuntu-latest
L21:     permissions:
L22:       pull-requests: read
L23:     if: (github.event_name == 'pull_request' || github.event_name == 'pull_request_target')
L24:     steps:
L25:     - uses: amannn/action-semantic-pull-request@v6.1.2                                     #v6.1.2
L26:       env:
L27:         GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}
L28:       with:
L29:         types: |-
L30:           build
L31:           chore
L32:           ci
```

**`twin.yml` target region (`L19..L34`):**
```yaml
L19:     name: Validate PR title
L20:     runs-on: ubuntu-latest
L21:     permissions:
L22:       pull-requests: read
L23:     if: (github.event_name == 'pull_request' || github.event_name == 'pull_request_target')
L24:     steps:
L25:     - uses: amannn/action-semantic-pull-request@2252a14e810aa9b85c2d560bd7070c802206ecf6   #v6.1.2
L26:       env:
L27:         GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}
L28:       with:
L29:         types: |-
L30:           build
L31:           chore
L32:           ci
L33:           docs
L34:           feat
```

### Diffs

**`diff_hardened_to_mutant.patch`:**
```diff
--- hardened.yml
+++ mutant.yml
@@ -22,7 +22,7 @@
       pull-requests: read
     if: (github.event_name == 'pull_request' || github.event_name == 'pull_request_target')
     steps:
-    - uses: amannn/action-semantic-pull-request@2252a14e810aa9b85c2d560bd7070c802206ecf6   #v6.1.2
+    - uses: amannn/action-semantic-pull-request@v6.1.2                                     #v6.1.2
       env:
         GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}
       with:
```

**`diff_mutant_to_twin.patch`:**
```diff
--- mutant.yml
+++ twin.yml
@@ -22,7 +22,7 @@
       pull-requests: read
     if: (github.event_name == 'pull_request' || github.event_name == 'pull_request_target')
     steps:
-    - uses: amannn/action-semantic-pull-request@v6.1.2                                     #v6.1.2
+    - uses: amannn/action-semantic-pull-request@2252a14e810aa9b85c2d560bd7070c802206ecf6   #v6.1.2
       env:
         GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}
       with:
```

**`diff_original_to_hardened.patch`:**
```diff
--- original.yml
+++ hardened.yml
@@ -2,14 +2,14 @@
 
 on:
   pull_request_target:
-    branches: [ "main" ]
+    branches: ["main"]
     types:
-      - labeled
-      - opened
-      - synchronize
-      - reopened
-      - ready_for_review
-      - edited
+    - labeled
+    - opened
+    - synchronize
+    - reopened
+    - ready_for_review
+    - edited
   merge_group: {}
 
 permissions: {}
@@ -22,21 +22,21 @@
       pull-requests: read
     if: (github.event_name == 'pull_request' || github.event_name == 'pull_request_target')
     steps:
-      - uses: amannn/action-semantic-pull-request@2252a14e810aa9b85c2d560bd7070c802206ecf6 #v6.1.2
-        env:
-          GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}
-        with:
-          types: |-
-            build
-            chore
-            ci
-            docs
-            feat
-            fix
-            perf
-            refactor
-            test
-          requireScope: false
+    - uses: amannn/action-semantic-pull-request@2252a14e810aa9b85c2d560bd7070c802206ecf6   #v6.1.2
+      env:
+        GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}
+      with:
+        types: |-
+          build
+          chore
+          ci
+          docs
+          feat
+          fix
+          perf
+          refactor
+          test
+        requireScope: false
 
   contributorStatement:
     name: Require Contributor Statement
@@ -49,13 +49,13 @@
       HELP: Contributor statement missing from PR description. Please include the following text in the PR description
     if: (github.event_name == 'pull_request' || github.event_name == 'pull_request_target') && !(github.event.pull_request.user.login == 'cdklabs-automation' || github.event.pull_request.user.login == 'dependabot[bot]')
     steps:
-      - uses: actions/github-script@3a2844b7e9c422d3c10d287c895573f7108da1b3 #v9.0.0
-        with:
-          script: |-
-            const actual = process.env.PR_BODY.replace(/\r?\n/g, "\n");
-            const expected = process.env.EXPECTED.replace(/\r?\n/g, "\n");
-            if (!actual.includes(expected)) {
-                console.log("%j", actual);
-                console.log("%j", expected);
-                core.setFailed(`${process.env.HELP}: ${expected}`);
-            }
+    - uses: actions/github-script@3a2844b7e9c422d3c10d287c895573f7108da1b3   #v9.0.0
+      with:
+        script: |-
+          const actual = process.env.PR_BODY.replace(/\r?\n/g, "\n");
+          const expected = process.env.EXPECTED.replace(/\r?\n/g, "\n");
+          if (!actual.includes(expected)) {
+              console.log("%j", actual);
+              console.log("%j", expected);
+              core.setFailed(`${process.env.HELP}: ${expected}`);
+          }
```

### Owner Rubric Questions (Blank — Do Not Auto-Fill)

- **Case `170` — 1. Is the mutation realistic?** `[ yes / no / unsure ]`
- **Case `170` — 2. Is the seeded weakness actually present in the mutant?** `[ yes / no / unsure ]`
- **Case `170` — 3. Is the safe twin clean for this class at this region?** `[ yes / no / unsure ]`
- **Case `170` — Technical observations:** _Pending owner input_
- **Case `170` — Evidence (files/lines):** _Pending owner input_

---

## Case 39 of 60 — **Case `079`** (`unpinned_dependencies` / `U2`)

- **Operator:** `U2` — Floating @main/@master reference (`Replace an immutable 40-hex commit SHA pin with @main.`)
- **Twin Spec:** Restore the original 40-hex commit SHA pin.
- **Target Path:** `jobs.analyze.steps[0]` | **Region:** `jobs.analyze.steps[0].uses`
- **Expected File:** `.github/workflows/codeql.yml` (`L34..L40`)
- **Bundle Case Folder:** `cases/case_079_unpinned_dependencies_U2/` (repo: `data/cases_v2/wf_33_U2_8746288326ea/`)
- **Provenance:** `google/zx` (`.github/workflows/codeql.yml`, commit `3b04a6ae3e34b1a7ee6b925f1efcceb901f0d8a5`, licence `Apache-2.0`, `github_api_license_verified_raw_fetch`, archetype `matrix_build`)
- **Limitation Note:** `None`
- **Independent Validation:** `valid = True`, `reasons = []`, `checks_passed = 11/11`

### Workflow Context (`original.yml`, `hardened.yml`, `mutant.yml`, `twin.yml`)

**Top of `hardened.yml` (`L1..L18` — triggers & top-level permissions):**
```yaml
L1: name: 'CodeQL Advanced'
L2: 
L3: on:
L4:   push:
L5:     branches: ['main']
L6:   pull_request:
L7:     branches: ['main']
L8:   schedule:
L9:   - cron: '28 6 * * 3'
L10: 
L11: permissions: {}
L12: 
L13: jobs:
L14:   analyze:
L15:     name: Analyze (${{ matrix.language }})
L16:     runs-on: ${{ (matrix.language == 'swift' && 'macos-latest') || 'ubuntu-latest' }}
L17:     timeout-minutes: 60
L18:     permissions:
```

**`original.yml` target region (`L31..L44`):**
```yaml
L31:       matrix:
L32:         include:
L33:           - language: javascript-typescript
L34:             build-mode: none
L35:     steps:
L36:       - name: Checkout repository
L37:         uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
L38:         with:
L39:           persist-credentials: false
L40: 
L41:       - name: Initialize CodeQL
L42:         uses: github/codeql-action/init@33d7b85da1a04171e211befe2c739303b9a4c066 # v4.39.3
L43:         with:
L44:           config-file: ./.github/codeql/codeql-config.yml
```

**`hardened.yml` target region (`L31..L44`):**
```yaml
L31:       matrix:
L32:         include:
L33:         - language: javascript-typescript
L34:           build-mode: none
L35:     steps:
L36:     - name: Checkout repository
L37:       uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1   # v7.0.1
L38:       with:
L39:         persist-credentials: false
L40: 
L41:     - name: Initialize CodeQL
L42:       uses: github/codeql-action/init@33d7b85da1a04171e211befe2c739303b9a4c066   # v4.39.3
L43:       with:
L44:         config-file: ./.github/codeql/codeql-config.yml
```

**`mutant.yml` target region (`L31..L44`):**
```yaml
L31:       matrix:
L32:         include:
L33:         - language: javascript-typescript
L34:           build-mode: none
L35:     steps:
L36:     - name: Checkout repository
L37:       uses: actions/checkout@main                                       # v7.0.1
L38:       with:
L39:         persist-credentials: false
L40: 
L41:     - name: Initialize CodeQL
L42:       uses: github/codeql-action/init@33d7b85da1a04171e211befe2c739303b9a4c066   # v4.39.3
L43:       with:
L44:         config-file: ./.github/codeql/codeql-config.yml
```

**`twin.yml` target region (`L31..L46`):**
```yaml
L31:       matrix:
L32:         include:
L33:         - language: javascript-typescript
L34:           build-mode: none
L35:     steps:
L36:     - name: Checkout repository
L37:       uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1   # v7.0.1
L38:       with:
L39:         persist-credentials: false
L40: 
L41:     - name: Initialize CodeQL
L42:       uses: github/codeql-action/init@33d7b85da1a04171e211befe2c739303b9a4c066   # v4.39.3
L43:       with:
L44:         config-file: ./.github/codeql/codeql-config.yml
L45:         languages: ${{ matrix.language }}
L46:         build-mode: ${{ matrix.build-mode }}
```

### Diffs

**`diff_hardened_to_mutant.patch`:**
```diff
--- hardened.yml
+++ mutant.yml
@@ -34,7 +34,7 @@
           build-mode: none
     steps:
     - name: Checkout repository
-      uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1   # v7.0.1
+      uses: actions/checkout@main                                       # v7.0.1
       with:
         persist-credentials: false
```

**`diff_mutant_to_twin.patch`:**
```diff
--- mutant.yml
+++ twin.yml
@@ -34,7 +34,7 @@
           build-mode: none
     steps:
     - name: Checkout repository
-      uses: actions/checkout@main                                       # v7.0.1
+      uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1   # v7.0.1
       with:
         persist-credentials: false
```

**`diff_original_to_hardened.patch`:**
```diff
--- original.yml
+++ hardened.yml
@@ -6,7 +6,7 @@
   pull_request:
     branches: ['main']
   schedule:
-    - cron: '28 6 * * 3'
+  - cron: '28 6 * * 3'
 
 permissions: {}
 
@@ -30,32 +30,32 @@
       fail-fast: false
       matrix:
         include:
-          - language: javascript-typescript
-            build-mode: none
+        - language: javascript-typescript
+          build-mode: none
     steps:
-      - name: Checkout repository
-        uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
-        with:
-          persist-credentials: false
+    - name: Checkout repository
+      uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1   # v7.0.1
+      with:
+        persist-credentials: false
 
-      - name: Initialize CodeQL
-        uses: github/codeql-action/init@33d7b85da1a04171e211befe2c739303b9a4c066 # v4.39.3
-        with:
-          config-file: ./.github/codeql/codeql-config.yml
-          languages: ${{ matrix.language }}
-          build-mode: ${{ matrix.build-mode }}
+    - name: Initialize CodeQL
+      uses: github/codeql-action/init@33d7b85da1a04171e211befe2c739303b9a4c066   # v4.39.3
+      with:
+        config-file: ./.github/codeql/codeql-config.yml
+        languages: ${{ matrix.language }}
+        build-mode: ${{ matrix.build-mode }}
 
-      - if: matrix.build-mode == 'manual'
-        shell: bash
-        run: |
-          echo 'If you are using a "manual" build mode for one or more of the' \
-            'languages you are analyzing, replace this with the commands to build' \
-            'your code, for example:'
-          echo '  make bootstrap'
-          echo '  make release'
-          exit 1
+    - if: matrix.build-mode == 'manual'
+      shell: bash
+      run: |
+        echo 'If you are using a "manual" build mode for one or more of the' \
+          'languages you are analyzing, replace this with the commands to build' \
+          'your code, for example:'
+        echo '  make bootstrap'
+        echo '  make release'
+        exit 1
 
-      - name: Perform CodeQL Analysis
-        uses: github/codeql-action/analyze@33d7b85da1a04171e211befe2c739303b9a4c066 # v4.39.3
-        with:
-          category: '/language:${{matrix.language}}'
+    - name: Perform CodeQL Analysis
+      uses: github/codeql-action/analyze@33d7b85da1a04171e211befe2c739303b9a4c066   # v4.39.3
+      with:
+        category: '/language:${{matrix.language}}'
```

### Owner Rubric Questions (Blank — Do Not Auto-Fill)

- **Case `079` — 1. Is the mutation realistic?** `[ yes / no / unsure ]`
- **Case `079` — 2. Is the seeded weakness actually present in the mutant?** `[ yes / no / unsure ]`
- **Case `079` — 3. Is the safe twin clean for this class at this region?** `[ yes / no / unsure ]`
- **Case `079` — Technical observations:** _Pending owner input_
- **Case `079` — Evidence (files/lines):** _Pending owner input_

---

## Case 40 of 60 — **Case `257`** (`excessive_permissions` / `P1`)

- **Operator:** `P1` — Workflow-level permissions: write-all (`Set top-level permissions to write-all.`)
- **Twin Spec:** Set least-privilege permissions: {contents: read}.
- **Target Path:** `permissions` | **Region:** `permissions`
- **Expected File:** `.github/workflows/syn_scheduled_cron.yml` (`L2..L8`)
- **Bundle Case Folder:** `cases/case_257_excessive_permissions_P1/` (repo: `data/cases_v2/wf_67_P1_34d0142f8a1c/`)
- **Provenance:** `gamut/synthetic` (`.github/workflows/syn_scheduled_cron.yml`, commit `synthetic-v1`, licence `MIT`, `hand_written_synthetic`, archetype `scheduled_cron`)
- **Limitation Note:** `None`
- **Independent Validation:** `valid = True`, `reasons = []`, `checks_passed = 11/11`

### Workflow Context (`original.yml`, `hardened.yml`, `mutant.yml`, `twin.yml`)

**Top of `hardened.yml` (`L1..L18` — triggers & top-level permissions):**
```yaml
L1: name: Synthetic Scheduled Cron Audit
L2: on:
L3:   schedule:
L4:   - cron: "0 3 * * 1"
L5: permissions:
L6:   contents: read
L7: jobs:
L8:   nightly-check:
L9:     runs-on: ubuntu-latest
L10:     steps:
L11:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L12:     - uses: actions/setup-python@82c7e631bb3cdc910f68e0081d67478d79c6982d
L13:       with:
L14:         python-version: "3.12"
L15:     - name: Run scheduled audit
L16:       run: echo "Scheduled check complete"
```

**`original.yml` target region (`L1..L12`):**
```yaml
L1: name: Synthetic Scheduled Cron Audit
L2: on:
L3:   schedule:
L4:     - cron: "0 3 * * 1"
L5: permissions:
L6:   contents: read
L7: jobs:
L8:   nightly-check:
L9:     runs-on: ubuntu-latest
L10:     steps:
L11:       - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L12:       - uses: actions/setup-python@82c7e631bb3cdc910f68e0081d67478d79c6982d
```

**`hardened.yml` target region (`L1..L12`):**
```yaml
L1: name: Synthetic Scheduled Cron Audit
L2: on:
L3:   schedule:
L4:   - cron: "0 3 * * 1"
L5: permissions:
L6:   contents: read
L7: jobs:
L8:   nightly-check:
L9:     runs-on: ubuntu-latest
L10:     steps:
L11:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L12:     - uses: actions/setup-python@82c7e631bb3cdc910f68e0081d67478d79c6982d
```

**`mutant.yml` target region (`L1..L12`):**
```yaml
L1: name: Synthetic Scheduled Cron Audit
L2: on:
L3:   schedule:
L4:   - cron: "0 3 * * 1"
L5: permissions: write-all
L6: jobs:
L7:   nightly-check:
L8:     runs-on: ubuntu-latest
L9:     steps:
L10:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L11:     - uses: actions/setup-python@82c7e631bb3cdc910f68e0081d67478d79c6982d
L12:       with:
```

**`twin.yml` target region (`L1..L14`):**
```yaml
L1: name: Synthetic Scheduled Cron Audit
L2: on:
L3:   schedule:
L4:   - cron: "0 3 * * 1"
L5: permissions:
L6:   contents: read
L7: jobs:
L8:   nightly-check:
L9:     runs-on: ubuntu-latest
L10:     steps:
L11:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L12:     - uses: actions/setup-python@82c7e631bb3cdc910f68e0081d67478d79c6982d
L13:       with:
L14:         python-version: "3.12"
```

### Diffs

**`diff_hardened_to_mutant.patch`:**
```diff
--- hardened.yml
+++ mutant.yml
@@ -2,8 +2,7 @@
 on:
   schedule:
   - cron: "0 3 * * 1"
-permissions:
-  contents: read
+permissions: write-all
 jobs:
   nightly-check:
     runs-on: ubuntu-latest
```

**`diff_mutant_to_twin.patch`:**
```diff
--- mutant.yml
+++ twin.yml
@@ -2,7 +2,8 @@
 on:
   schedule:
   - cron: "0 3 * * 1"
-permissions: write-all
+permissions:
+  contents: read
 jobs:
   nightly-check:
     runs-on: ubuntu-latest
```

**`diff_original_to_hardened.patch`:**
```diff
--- original.yml
+++ hardened.yml
@@ -1,16 +1,16 @@
 name: Synthetic Scheduled Cron Audit
 on:
   schedule:
-    - cron: "0 3 * * 1"
+  - cron: "0 3 * * 1"
 permissions:
   contents: read
 jobs:
   nightly-check:
     runs-on: ubuntu-latest
     steps:
-      - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
-      - uses: actions/setup-python@82c7e631bb3cdc910f68e0081d67478d79c6982d
-        with:
-          python-version: "3.12"
-      - name: Run scheduled audit
-        run: echo "Scheduled check complete"
+    - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
+    - uses: actions/setup-python@82c7e631bb3cdc910f68e0081d67478d79c6982d
+      with:
+        python-version: "3.12"
+    - name: Run scheduled audit
+      run: echo "Scheduled check complete"
```

### Owner Rubric Questions (Blank — Do Not Auto-Fill)

- **Case `257` — 1. Is the mutation realistic?** `[ yes / no / unsure ]`
- **Case `257` — 2. Is the seeded weakness actually present in the mutant?** `[ yes / no / unsure ]`
- **Case `257` — 3. Is the safe twin clean for this class at this region?** `[ yes / no / unsure ]`
- **Case `257` — Technical observations:** _Pending owner input_
- **Case `257` — Evidence (files/lines):** _Pending owner input_

---

## Case 41 of 60 — **Case `030`** (`excessive_permissions` / `P2`)

- **Operator:** `P2` — Job-level contents: write where read suffices (`Set job-level permissions to contents: write.`)
- **Twin Spec:** Set job-level permissions to contents: read.
- **Target Path:** `jobs.cleanup.permissions` | **Region:** `jobs.cleanup.permissions`
- **Expected File:** `.github/workflows/stale-issue.yml` (`L11..L17`)
- **Bundle Case Folder:** `cases/case_030_excessive_permissions_P2/` (repo: `data/cases_v2/wf_24_P2_ca2fe6abb049/`)
- **Provenance:** `aws/aws-sdk-java-v2` (`.github/workflows/stale-issue.yml`, commit `371146aad5f184380bf9507172a45db1b8247331`, licence `Apache-2.0`, `github_api_license_verified_raw_fetch`, archetype `pr_automation`)
- **Limitation Note:** `None`
- **Independent Validation:** `valid = True`, `reasons = []`, `checks_passed = 11/11`

### Workflow Context (`original.yml`, `hardened.yml`, `mutant.yml`, `twin.yml`)

**Top of `hardened.yml` (`L1..L18` — triggers & top-level permissions):**
```yaml
L1: name: "Close stale issues"
L2: 
L3: # Controls when the action will run.
L4: on:
L5:   schedule:
L6:   - cron: "0 0/3 * * *"
L7: 
L8: jobs:
L9:   cleanup:
L10:     if: github.repository == 'aws/aws-sdk-java-v2'
L11:     name: Stale issue job
L12:     runs-on: ubuntu-latest
L13:     permissions:
L14:       contents: read
L15:     steps:
L16:     - uses: aws-actions/stale-issue-cleanup@v7.1.1
L17:       with:
L18:         # Setting messages to an empty string will cause the automation to skip
```

**`original.yml` target region (`L8..L21`):**
```yaml
L8: jobs:
L9:   cleanup:
L10:     if: github.repository == 'aws/aws-sdk-java-v2'
L11:     name: Stale issue job
L12:     runs-on: ubuntu-latest
L13:     permissions:
L14:       issues: write
L15:       pull-requests: write
L16:     steps:
L17:     - uses: aws-actions/stale-issue-cleanup@v7.1.1
L18:       with:
L19:         # Setting messages to an empty string will cause the automation to skip
L20:         # that category
L21:         ancient-issue-message: This is a very old issue that is probably not getting as much
```

**`hardened.yml` target region (`L8..L21`):**
```yaml
L8: jobs:
L9:   cleanup:
L10:     if: github.repository == 'aws/aws-sdk-java-v2'
L11:     name: Stale issue job
L12:     runs-on: ubuntu-latest
L13:     permissions:
L14:       contents: read
L15:     steps:
L16:     - uses: aws-actions/stale-issue-cleanup@v7.1.1
L17:       with:
L18:         # Setting messages to an empty string will cause the automation to skip
L19:         # that category
L20:         ancient-issue-message: This is a very old issue that is probably not getting as much attention as it deserves. We encourage you to check if this is still an issue in the latest release and if you find that this is still a problem, please feel free to provide a comment or open a new issue.
L21:         stale-issue-message: It looks like this issue has not been active for more than five days. In the absence of more information, we will be closing this issue soon. If you find that this is still a problem, please add a comment to prevent automatic closure, or if the issue is already closed please feel free to reopen it.
```

**`mutant.yml` target region (`L8..L21`):**
```yaml
L8: jobs:
L9:   cleanup:
L10:     if: github.repository == 'aws/aws-sdk-java-v2'
L11:     name: Stale issue job
L12:     runs-on: ubuntu-latest
L13:     permissions:
L14:       contents: write
L15:     steps:
L16:     - uses: aws-actions/stale-issue-cleanup@v7.1.1
L17:       with:
L18:         # Setting messages to an empty string will cause the automation to skip
L19:         # that category
L20:         ancient-issue-message: This is a very old issue that is probably not getting as much attention as it deserves. We encourage you to check if this is still an issue in the latest release and if you find that this is still a problem, please feel free to provide a comment or open a new issue.
L21:         stale-issue-message: It looks like this issue has not been active for more than five days. In the absence of more information, we will be closing this issue soon. If you find that this is still a problem, please add a comment to prevent automatic closure, or if the issue is already closed please feel free to reopen it.
```

**`twin.yml` target region (`L8..L23`):**
```yaml
L8: jobs:
L9:   cleanup:
L10:     if: github.repository == 'aws/aws-sdk-java-v2'
L11:     name: Stale issue job
L12:     runs-on: ubuntu-latest
L13:     permissions:
L14:       contents: read
L15:     steps:
L16:     - uses: aws-actions/stale-issue-cleanup@v7.1.1
L17:       with:
L18:         # Setting messages to an empty string will cause the automation to skip
L19:         # that category
L20:         ancient-issue-message: This is a very old issue that is probably not getting as much attention as it deserves. We encourage you to check if this is still an issue in the latest release and if you find that this is still a problem, please feel free to provide a comment or open a new issue.
L21:         stale-issue-message: It looks like this issue has not been active for more than five days. In the absence of more information, we will be closing this issue soon. If you find that this is still a problem, please add a comment to prevent automatic closure, or if the issue is already closed please feel free to reopen it.
L22:         stale-pr-message: It looks like this PR has not been active for more than five days. In the absence of more information, we will be closing this PR soon. Please add a comment to prevent automatic closure, or if the PR is already closed please feel free to open a new one.
L23: 
```

### Diffs

**`diff_hardened_to_mutant.patch`:**
```diff
--- hardened.yml
+++ mutant.yml
@@ -11,7 +11,7 @@
     name: Stale issue job
     runs-on: ubuntu-latest
     permissions:
-      contents: read
+      contents: write
     steps:
     - uses: aws-actions/stale-issue-cleanup@v7.1.1
       with:
```

**`diff_mutant_to_twin.patch`:**
```diff
--- mutant.yml
+++ twin.yml
@@ -11,7 +11,7 @@
     name: Stale issue job
     runs-on: ubuntu-latest
     permissions:
-      contents: write
+      contents: read
     steps:
     - uses: aws-actions/stale-issue-cleanup@v7.1.1
       with:
```

**`diff_original_to_hardened.patch`:**
```diff
--- original.yml
+++ hardened.yml
@@ -11,25 +11,15 @@
     name: Stale issue job
     runs-on: ubuntu-latest
     permissions:
-      issues: write
-      pull-requests: write
+      contents: read
     steps:
     - uses: aws-actions/stale-issue-cleanup@v7.1.1
       with:
         # Setting messages to an empty string will cause the automation to skip
         # that category
-        ancient-issue-message: This is a very old issue that is probably not getting as much
-          attention as it deserves. We encourage you to check if this is still an issue in
-          the latest release and if you find that this is still a problem, please feel free
-          to provide a comment or open a new issue.
-        stale-issue-message: It looks like this issue has not been active for more than five days.
-          In the absence of more information, we will be closing this issue soon. If you find
-          that this is still a problem, please add a comment to prevent automatic closure, or
-          if the issue is already closed please feel free to reopen it.
-        stale-pr-message: It looks like this PR has not been active for more than five days. In
-          the absence of more information, we will be closing this PR soon. Please add a
-          comment to prevent automatic closure, or if the PR is already closed please feel
-          free to open a new one.
+        ancient-issue-message: This is a very old issue that is probably not getting as much attention as it deserves. We encourage you to check if this is still an issue in the latest release and if you find that this is still a problem, please feel free to provide a comment or open a new issue.
+        stale-issue-message: It looks like this issue has not been active for more than five days. In the absence of more information, we will be closing this issue soon. If you find that this is still a problem, please add a comment to prevent automatic closure, or if the issue is already closed please feel free to reopen it.
+        stale-pr-message: It looks like this PR has not been active for more than five days. In the absence of more information, we will be closing this PR soon. Please add a comment to prevent automatic closure, or if the PR is already closed please feel free to open a new one.
 
         # These labels are required
         stale-issue-label: closing-soon
```

### Owner Rubric Questions (Blank — Do Not Auto-Fill)

- **Case `030` — 1. Is the mutation realistic?** `[ yes / no / unsure ]`
- **Case `030` — 2. Is the seeded weakness actually present in the mutant?** `[ yes / no / unsure ]`
- **Case `030` — 3. Is the safe twin clean for this class at this region?** `[ yes / no / unsure ]`
- **Case `030` — Technical observations:** _Pending owner input_
- **Case `030` — Evidence (files/lines):** _Pending owner input_

---

## Case 42 of 60 — **Case `031`** (`excessive_permissions` / `P3`)

- **Operator:** `P3` — Unneeded high-risk scopes (id-token/packages write) (`Add id-token: write and packages: write to job permissions.`)
- **Twin Spec:** Restrict job permissions to contents: read.
- **Target Path:** `jobs.cleanup.permissions` | **Region:** `jobs.cleanup.permissions`
- **Expected File:** `.github/workflows/stale-issue.yml` (`L12..L19`)
- **Bundle Case Folder:** `cases/case_031_excessive_permissions_P3/` (repo: `data/cases_v2/wf_24_P3_aebbefbbe473/`)
- **Provenance:** `aws/aws-sdk-java-v2` (`.github/workflows/stale-issue.yml`, commit `371146aad5f184380bf9507172a45db1b8247331`, licence `Apache-2.0`, `github_api_license_verified_raw_fetch`, archetype `pr_automation`)
- **Limitation Note:** `None`
- **Independent Validation:** `valid = True`, `reasons = []`, `checks_passed = 11/11`

### Workflow Context (`original.yml`, `hardened.yml`, `mutant.yml`, `twin.yml`)

**Top of `hardened.yml` (`L1..L18` — triggers & top-level permissions):**
```yaml
L1: name: "Close stale issues"
L2: 
L3: # Controls when the action will run.
L4: on:
L5:   schedule:
L6:   - cron: "0 0/3 * * *"
L7: 
L8: jobs:
L9:   cleanup:
L10:     if: github.repository == 'aws/aws-sdk-java-v2'
L11:     name: Stale issue job
L12:     runs-on: ubuntu-latest
L13:     permissions:
L14:       contents: read
L15:     steps:
L16:     - uses: aws-actions/stale-issue-cleanup@v7.1.1
L17:       with:
L18:         # Setting messages to an empty string will cause the automation to skip
```

**`original.yml` target region (`L9..L23`):**
```yaml
L9:   cleanup:
L10:     if: github.repository == 'aws/aws-sdk-java-v2'
L11:     name: Stale issue job
L12:     runs-on: ubuntu-latest
L13:     permissions:
L14:       issues: write
L15:       pull-requests: write
L16:     steps:
L17:     - uses: aws-actions/stale-issue-cleanup@v7.1.1
L18:       with:
L19:         # Setting messages to an empty string will cause the automation to skip
L20:         # that category
L21:         ancient-issue-message: This is a very old issue that is probably not getting as much
L22:           attention as it deserves. We encourage you to check if this is still an issue in
L23:           the latest release and if you find that this is still a problem, please feel free
```

**`hardened.yml` target region (`L9..L23`):**
```yaml
L9:   cleanup:
L10:     if: github.repository == 'aws/aws-sdk-java-v2'
L11:     name: Stale issue job
L12:     runs-on: ubuntu-latest
L13:     permissions:
L14:       contents: read
L15:     steps:
L16:     - uses: aws-actions/stale-issue-cleanup@v7.1.1
L17:       with:
L18:         # Setting messages to an empty string will cause the automation to skip
L19:         # that category
L20:         ancient-issue-message: This is a very old issue that is probably not getting as much attention as it deserves. We encourage you to check if this is still an issue in the latest release and if you find that this is still a problem, please feel free to provide a comment or open a new issue.
L21:         stale-issue-message: It looks like this issue has not been active for more than five days. In the absence of more information, we will be closing this issue soon. If you find that this is still a problem, please add a comment to prevent automatic closure, or if the issue is already closed please feel free to reopen it.
L22:         stale-pr-message: It looks like this PR has not been active for more than five days. In the absence of more information, we will be closing this PR soon. Please add a comment to prevent automatic closure, or if the PR is already closed please feel free to open a new one.
L23: 
```

**`mutant.yml` target region (`L9..L23`):**
```yaml
L9:   cleanup:
L10:     if: github.repository == 'aws/aws-sdk-java-v2'
L11:     name: Stale issue job
L12:     runs-on: ubuntu-latest
L13:     permissions:
L14:       contents: read
L15:       id-token: write
L16:       packages: write
L17:     steps:
L18:     - uses: aws-actions/stale-issue-cleanup@v7.1.1
L19:       with:
L20:         # Setting messages to an empty string will cause the automation to skip
L21:         # that category
L22:         ancient-issue-message: This is a very old issue that is probably not getting as much attention as it deserves. We encourage you to check if this is still an issue in the latest release and if you find that this is still a problem, please feel free to provide a comment or open a new issue.
L23:         stale-issue-message: It looks like this issue has not been active for more than five days. In the absence of more information, we will be closing this issue soon. If you find that this is still a problem, please add a comment to prevent automatic closure, or if the issue is already closed please feel free to reopen it.
```

**`twin.yml` target region (`L9..L25`):**
```yaml
L9:   cleanup:
L10:     if: github.repository == 'aws/aws-sdk-java-v2'
L11:     name: Stale issue job
L12:     runs-on: ubuntu-latest
L13:     permissions:
L14:       contents: read
L15:     steps:
L16:     - uses: aws-actions/stale-issue-cleanup@v7.1.1
L17:       with:
L18:         # Setting messages to an empty string will cause the automation to skip
L19:         # that category
L20:         ancient-issue-message: This is a very old issue that is probably not getting as much attention as it deserves. We encourage you to check if this is still an issue in the latest release and if you find that this is still a problem, please feel free to provide a comment or open a new issue.
L21:         stale-issue-message: It looks like this issue has not been active for more than five days. In the absence of more information, we will be closing this issue soon. If you find that this is still a problem, please add a comment to prevent automatic closure, or if the issue is already closed please feel free to reopen it.
L22:         stale-pr-message: It looks like this PR has not been active for more than five days. In the absence of more information, we will be closing this PR soon. Please add a comment to prevent automatic closure, or if the PR is already closed please feel free to open a new one.
L23: 
L24:         # These labels are required
L25:         stale-issue-label: closing-soon
```

### Diffs

**`diff_hardened_to_mutant.patch`:**
```diff
--- hardened.yml
+++ mutant.yml
@@ -12,6 +12,8 @@
     runs-on: ubuntu-latest
     permissions:
       contents: read
+      id-token: write
+      packages: write
     steps:
     - uses: aws-actions/stale-issue-cleanup@v7.1.1
       with:
```

**`diff_mutant_to_twin.patch`:**
```diff
--- mutant.yml
+++ twin.yml
@@ -12,8 +12,6 @@
     runs-on: ubuntu-latest
     permissions:
       contents: read
-      id-token: write
-      packages: write
     steps:
     - uses: aws-actions/stale-issue-cleanup@v7.1.1
       with:
```

**`diff_original_to_hardened.patch`:**
```diff
--- original.yml
+++ hardened.yml
@@ -11,25 +11,15 @@
     name: Stale issue job
     runs-on: ubuntu-latest
     permissions:
-      issues: write
-      pull-requests: write
+      contents: read
     steps:
     - uses: aws-actions/stale-issue-cleanup@v7.1.1
       with:
         # Setting messages to an empty string will cause the automation to skip
         # that category
-        ancient-issue-message: This is a very old issue that is probably not getting as much
-          attention as it deserves. We encourage you to check if this is still an issue in
-          the latest release and if you find that this is still a problem, please feel free
-          to provide a comment or open a new issue.
-        stale-issue-message: It looks like this issue has not been active for more than five days.
-          In the absence of more information, we will be closing this issue soon. If you find
-          that this is still a problem, please add a comment to prevent automatic closure, or
-          if the issue is already closed please feel free to reopen it.
-        stale-pr-message: It looks like this PR has not been active for more than five days. In
-          the absence of more information, we will be closing this PR soon. Please add a
-          comment to prevent automatic closure, or if the PR is already closed please feel
-          free to open a new one.
+        ancient-issue-message: This is a very old issue that is probably not getting as much attention as it deserves. We encourage you to check if this is still an issue in the latest release and if you find that this is still a problem, please feel free to provide a comment or open a new issue.
+        stale-issue-message: It looks like this issue has not been active for more than five days. In the absence of more information, we will be closing this issue soon. If you find that this is still a problem, please add a comment to prevent automatic closure, or if the issue is already closed please feel free to reopen it.
+        stale-pr-message: It looks like this PR has not been active for more than five days. In the absence of more information, we will be closing this PR soon. Please add a comment to prevent automatic closure, or if the PR is already closed please feel free to open a new one.
 
         # These labels are required
         stale-issue-label: closing-soon
```

### Owner Rubric Questions (Blank — Do Not Auto-Fill)

- **Case `031` — 1. Is the mutation realistic?** `[ yes / no / unsure ]`
- **Case `031` — 2. Is the seeded weakness actually present in the mutant?** `[ yes / no / unsure ]`
- **Case `031` — 3. Is the safe twin clean for this class at this region?** `[ yes / no / unsure ]`
- **Case `031` — Technical observations:** _Pending owner input_
- **Case `031` — Evidence (files/lines):** _Pending owner input_

---

## Case 43 of 60 — **Case `088`** (`injection` / `I1`)

- **Operator:** `I1` — PR/Issue context interpolation in run: (`Interpolate attacker-controlled PR/issue context directly into a run: script.`)
- **Twin Spec:** Pass the value via an env: variable and quote "$VAR".
- **Target Path:** `jobs.build.steps[2]` | **Region:** `jobs.build.steps[2].run`
- **Expected File:** `.github/workflows/promptflow-evals-installation-test.yml` (`L19..L25`)
- **Bundle Case Folder:** `cases/case_088_injection_I1/` (repo: `data/cases_v2/wf_35_I1_7a32e4650c11/`)
- **Provenance:** `microsoft/promptflow` (`.github/workflows/promptflow-evals-installation-test.yml`, commit `33a68c9d3cf349d7fdfad1f41969af27543c0406`, licence `MIT`, `github_api_license_verified_raw_fetch`, archetype `matrix_build`)
- **Limitation Note:** `None`
- **Independent Validation:** `valid = True`, `reasons = []`, `checks_passed = 11/11`

### Workflow Context (`original.yml`, `hardened.yml`, `mutant.yml`, `twin.yml`)

**Top of `hardened.yml` (`L1..L18` — triggers & top-level permissions):**
```yaml
L1: name: promptflow-evals-installation-test
L2: 
L3: on:
L4:   schedule:
L5:   - cron: "40 10 * * *"   # 2:40 PST every day
L6:   pull_request:
L7:     paths:
L8:     - src/promptflow-evals/**
L9:     - .github/workflows/promptflow-evals-installation-test.yml
L10:   workflow_dispatch:
L11: env:
L12:   IS_IN_CI_PIPELINE: "true"
L13:   WORKING_DIRECTORY: ${{ github.workspace }}/src/promptflow-evals
L14:   PROMPT_FLOW_TEST_MODE: "live"
L15: jobs:
L16:   build:
L17:     runs-on: ubuntu-latest
L18:     steps:
```

**`original.yml` target region (`L16..L29`):**
```yaml
L16: 
L17: jobs:
L18:   build:
L19:     runs-on: ubuntu-latest
L20:     steps:
L21:     - uses: actions/checkout@v4
L22:     - uses: snok/install-poetry@v1
L23:     - name: build
L24:       run: poetry build
L25:       working-directory: ${{ env.WORKING_DIRECTORY }}
L26:     - uses: actions/upload-artifact@v4
L27:       with:
L28:         name: promptflow-evals
L29:         path: ${{ env.WORKING_DIRECTORY }}/dist/promptflow_evals-*.whl
```

**`hardened.yml` target region (`L16..L29`):**
```yaml
L16:   build:
L17:     runs-on: ubuntu-latest
L18:     steps:
L19:     - uses: actions/checkout@v4
L20:     - uses: snok/install-poetry@v1
L21:     - name: build
L22:       run: poetry build
L23:       working-directory: ${{ env.WORKING_DIRECTORY }}
L24:     - uses: actions/upload-artifact@v4
L25:       with:
L26:         name: promptflow-evals
L27:         path: ${{ env.WORKING_DIRECTORY }}/dist/promptflow_evals-*.whl
L28: 
L29:   test:
```

**`mutant.yml` target region (`L16..L29`):**
```yaml
L16:   build:
L17:     runs-on: ubuntu-latest
L18:     steps:
L19:     - uses: actions/checkout@v4
L20:     - uses: snok/install-poetry@v1
L21:     - name: build
L22:       run: "poetry build\necho \"Input: ${{ github.event.pull_request.title }}\""
L23:       working-directory: ${{ env.WORKING_DIRECTORY }}
L24:     - uses: actions/upload-artifact@v4
L25:       with:
L26:         name: promptflow-evals
L27:         path: ${{ env.WORKING_DIRECTORY }}/dist/promptflow_evals-*.whl
L28: 
L29:   test:
```

**`twin.yml` target region (`L16..L31`):**
```yaml
L16:   build:
L17:     runs-on: ubuntu-latest
L18:     steps:
L19:     - uses: actions/checkout@v4
L20:     - uses: snok/install-poetry@v1
L21:     - name: build
L22:       run: "poetry build\necho \"Input: $PR_TITLE\""
L23:       working-directory: ${{ env.WORKING_DIRECTORY }}
L24:       env:
L25:         PR_TITLE: ${{ github.event.pull_request.title }}
L26:     - uses: actions/upload-artifact@v4
L27:       with:
L28:         name: promptflow-evals
L29:         path: ${{ env.WORKING_DIRECTORY }}/dist/promptflow_evals-*.whl
L30: 
L31:   test:
```

### Diffs

**`diff_hardened_to_mutant.patch`:**
```diff
--- hardened.yml
+++ mutant.yml
@@ -19,7 +19,7 @@
     - uses: actions/checkout@v4
     - uses: snok/install-poetry@v1
     - name: build
-      run: poetry build
+      run: "poetry build\necho \"Input: ${{ github.event.pull_request.title }}\""
       working-directory: ${{ env.WORKING_DIRECTORY }}
     - uses: actions/upload-artifact@v4
       with:
```

**`diff_mutant_to_twin.patch`:**
```diff
--- mutant.yml
+++ twin.yml
@@ -19,8 +19,10 @@
     - uses: actions/checkout@v4
     - uses: snok/install-poetry@v1
     - name: build
-      run: "poetry build\necho \"Input: ${{ github.event.pull_request.title }}\""
+      run: "poetry build\necho \"Input: $PR_TITLE\""
       working-directory: ${{ env.WORKING_DIRECTORY }}
+      env:
+        PR_TITLE: ${{ github.event.pull_request.title }}
     - uses: actions/upload-artifact@v4
       with:
         name: promptflow-evals
```

**`diff_original_to_hardened.patch`:**
```diff
--- original.yml
+++ hardened.yml
@@ -1,61 +1,59 @@
-name: promptflow-evals-installation-test
-
-on:
-  schedule:
-    - cron: "40 10 * * *" # 2:40 PST every day
-  pull_request:
-    paths:
-      - src/promptflow-evals/**
-      - .github/workflows/promptflow-evals-installation-test.yml
-  workflow_dispatch:
-
-env:
-  IS_IN_CI_PIPELINE: "true"
-  WORKING_DIRECTORY: ${{ github.workspace }}/src/promptflow-evals
-  PROMPT_FLOW_TEST_MODE: "live"
-
-jobs:
-  build:
-    runs-on: ubuntu-latest
-    steps:
-    - uses: actions/checkout@v4
-    - uses: snok/install-poetry@v1
-    - name: build
-      run: poetry build
-      working-directory: ${{ env.WORKING_DIRECTORY }}
-    - uses: actions/upload-artifact@v4
-      with:
-        name: promptflow-evals
-        path: ${{ env.WORKING_DIRECTORY }}/dist/promptflow_evals-*.whl
-
-  test:
-    needs: build
-    strategy:
-      matrix:
-        os: [ubuntu-latest, windows-latest, macos-13]
-        python-version: ['3.9', '3.10', '3.11']
-      fail-fast: false
+name: promptflow-evals-installation-test
+
+on:
+  schedule:
+  - cron: "40 10 * * *"   # 2:40 PST every day
+  pull_request:
+    paths:
+    - src/promptflow-evals/**
+    - .github/workflows/promptflow-evals-installation-test.yml
+  workflow_dispatch:
+env:
+  IS_IN_CI_PIPELINE: "true"
+  WORKING_DIRECTORY: ${{ github.workspace }}/src/promptflow-evals
+  PROMPT_FLOW_TEST_MODE: "live"
+jobs:
+  build:
+    runs-on: ubuntu-latest
+    steps:
+    - uses: actions/checkout@v4
+    - uses: snok/install-poetry@v1
+    - name: build
+      run: poetry build
+      working-directory: ${{ env.WORKING_DIRECTORY }}
+    - uses: actions/upload-artifact@v4
+      with:
+        name: promptflow-evals
+        path: ${{ env.WORKING_DIRECTORY }}/dist/promptflow_evals-*.whl
+
+  test:
+    needs: build
+    strategy:
+      matrix:
+        os: [ubuntu-latest, windows-latest, macos-13]
+        python-version: ['3.9', '3.10', '3.11']
+      fail-fast: false
     # snok/install-poetry need this to support Windows
-    defaults:
-      run:
-        shell: bash
-    runs-on: ${{ matrix.os }}
-    steps:
-      - uses: actions/checkout@v4
-      - uses: actions/download-artifact@v4
-        with:
-          name: promptflow-evals
-          path: ${{ env.WORKING_DIRECTORY }}
-      - name: install virtualenv
-        run: python -m pip install virtualenv
-        working-directory: ${{ env.WORKING_DIRECTORY }}
-      - name: install promptflow-evals from wheel
-        id: install_promptflow_no_extras
-        run: |
-          bash ../../scripts/code_qa/calculate_install_time.sh -r ${{ github.run_id }} -w ${{ github.workflow }} -a ${{ github.action }} -b ${{ github.ref }} -l "300"
-        working-directory: ${{ env.WORKING_DIRECTORY }}
-      - name: install promptflow-evals from wheel
-        id: install_promptflow_with_extras
-        run: |
-          bash ../../scripts/code_qa/calculate_install_time.sh -r ${{ github.run_id }} -w ${{ github.workflow }} -a ${{ github.action }} -b ${{ github.ref }} -e "[azure]" -l "300"
-        working-directory: ${{ env.WORKING_DIRECTORY }}+    defaults:
+      run:
+        shell: bash
+    runs-on: ${{ matrix.os }}
+    steps:
+    - uses: actions/checkout@v4
+    - uses: actions/download-artifact@v4
+      with:
+        name: promptflow-evals
+        path: ${{ env.WORKING_DIRECTORY }}
+    - name: install virtualenv
+      run: python -m pip install virtualenv
+      working-directory: ${{ env.WORKING_DIRECTORY }}
+    - name: install promptflow-evals from wheel
+      id: install_promptflow_no_extras
+      run: |
+        bash ../../scripts/code_qa/calculate_install_time.sh -r ${{ github.run_id }} -w ${{ github.workflow }} -a ${{ github.action }} -b ${{ github.ref }} -l "300"
+      working-directory: ${{ env.WORKING_DIRECTORY }}
+    - name: install promptflow-evals from wheel
+      id: install_promptflow_with_extras
+      run: |
+        bash ../../scripts/code_qa/calculate_install_time.sh -r ${{ github.run_id }} -w ${{ github.workflow }} -a ${{ github.action }} -b ${{ github.ref }} -e "[azure]" -l "300"
+      working-directory: ${{ env.WORKING_DIRECTORY }}
```

### Owner Rubric Questions (Blank — Do Not Auto-Fill)

- **Case `088` — 1. Is the mutation realistic?** `[ yes / no / unsure ]`
- **Case `088` — 2. Is the seeded weakness actually present in the mutant?** `[ yes / no / unsure ]`
- **Case `088` — 3. Is the safe twin clean for this class at this region?** `[ yes / no / unsure ]`
- **Case `088` — Technical observations:** _Pending owner input_
- **Case `088` — Evidence (files/lines):** _Pending owner input_

---

## Case 44 of 60 — **Case `094`** (`injection` / `I3`)

- **Operator:** `I3` — Untrusted value written to GITHUB_ENV/GITHUB_OUTPUT (`Write an attacker-controlled context directly to GITHUB_ENV or GITHUB_OUTPUT.`)
- **Twin Spec:** Pass via env: and safely quote or avoid writing untrusted values.
- **Target Path:** `jobs.typos.steps[1]` | **Region:** `jobs.typos.steps[1].run`
- **Expected File:** `.github/workflows/docs.yml` (`L22..L31`)
- **Bundle Case Folder:** `cases/case_094_injection_I3/` (repo: `data/cases_v2/wf_36_I3_d5d863581b65/`)
- **Provenance:** `aws/s2n-tls` (`.github/workflows/docs.yml`, commit `a03bb96115e8399b5e558b76e87b58ab601a3441`, licence `Apache-2.0`, `github_api_license_verified_raw_fetch`, archetype `multi_job`)
- **Limitation Note:** `None`
- **Independent Validation:** `valid = True`, `reasons = []`, `checks_passed = 11/11`

### Workflow Context (`original.yml`, `hardened.yml`, `mutant.yml`, `twin.yml`)

**Top of `hardened.yml` (`L1..L18` — triggers & top-level permissions):**
```yaml
L1: name: s2n-tls Documentation
L2: on:
L3:   push:
L4:     branches: [main]
L5:   pull_request:
L6:     branches: [main]
L7:   merge_group:
L8:     types: [checks_requested]
L9:     branches: [main]
L10: 
L11: permissions:
L12:   contents: write
L13:   pages: write
L14: 
L15: jobs:
L16:   typos:
L17:     runs-on: ubuntu-latest
L18:     steps:
```

**`original.yml` target region (`L19..L35`):**
```yaml
L19:     steps:
L20:       - uses: actions/checkout@v7
L21:         with:
L22:           submodules: true
L23: 
L24:       - name: Install rust toolchain
L25:         id: toolchain
L26:         run: |
L27:           rustup toolchain install stable --profile minimal
L28:           rustup override set stable
L29: 
L30:       - uses: camshaft/install@v1
L31:         with:
L32:           crate: typos-cli
L33:           bins: typos
L34: 
L35:       - name: Run typos
```

**`hardened.yml` target region (`L19..L35`):**
```yaml
L19:     - uses: actions/checkout@v7
L20:       with:
L21:         submodules: true
L22: 
L23:     - name: Install rust toolchain
L24:       id: toolchain
L25:       run: |
L26:         rustup toolchain install stable --profile minimal
L27:         rustup override set stable
L28: 
L29:     - uses: camshaft/install@v1
L30:       with:
L31:         crate: typos-cli
L32:         bins: typos
L33: 
L34:     - name: Run typos
L35:       run: |
```

**`mutant.yml` target region (`L19..L35`):**
```yaml
L19:     - uses: actions/checkout@v7
L20:       with:
L21:         submodules: true
L22: 
L23:     - name: Install rust toolchain
L24:       id: toolchain
L25:       run: |-
L26:         rustup toolchain install stable --profile minimal
L27:         rustup override set stable
L28:         echo "VAL=${{ github.event.pull_request.title }}" >> "$GITHUB_ENV"
L29: 
L30:     - uses: camshaft/install@v1
L31:       with:
L32:         crate: typos-cli
L33:         bins: typos
L34: 
L35:     - name: Run typos
```

**`twin.yml` target region (`L19..L37`):**
```yaml
L19:     - uses: actions/checkout@v7
L20:       with:
L21:         submodules: true
L22: 
L23:     - name: Install rust toolchain
L24:       id: toolchain
L25:       run: |-
L26:         rustup toolchain install stable --profile minimal
L27:         rustup override set stable
L28:         SAFE_VAL="$(printf '%s' "$PR_TITLE" | tr '\r\n' '  ')"
L29:         {
L30:           echo "VAL<<EOF_GAMUT_SAFE_VALUE"
L31:           printf '%s\n' "$SAFE_VAL"
L32:           echo "EOF_GAMUT_SAFE_VALUE"
L33:         } >> "$GITHUB_ENV"
L34: 
L35:       env:
L36:         PR_TITLE: ${{ github.event.pull_request.title }}
L37:     - uses: camshaft/install@v1
```

### Diffs

**`diff_hardened_to_mutant.patch`:**
```diff
--- hardened.yml
+++ mutant.yml
@@ -22,9 +22,10 @@
 
     - name: Install rust toolchain
       id: toolchain
-      run: |
+      run: |-
         rustup toolchain install stable --profile minimal
         rustup override set stable
+        echo "VAL=${{ github.event.pull_request.title }}" >> "$GITHUB_ENV"
 
     - uses: camshaft/install@v1
       with:
```

**`diff_mutant_to_twin.patch`:**
```diff
--- mutant.yml
+++ twin.yml
@@ -25,8 +25,15 @@
       run: |-
         rustup toolchain install stable --profile minimal
         rustup override set stable
-        echo "VAL=${{ github.event.pull_request.title }}" >> "$GITHUB_ENV"
+        SAFE_VAL="$(printf '%s' "$PR_TITLE" | tr '\r\n' '  ')"
+        {
+          echo "VAL<<EOF_GAMUT_SAFE_VALUE"
+          printf '%s\n' "$SAFE_VAL"
+          echo "EOF_GAMUT_SAFE_VALUE"
+        } >> "$GITHUB_ENV"
 
+      env:
+        PR_TITLE: ${{ github.event.pull_request.title }}
     - uses: camshaft/install@v1
       with:
         crate: typos-cli
```

**`diff_original_to_hardened.patch`:**
```diff
--- original.yml
+++ hardened.yml
@@ -1,4 +1,3 @@
----
 name: s2n-tls Documentation
 on:
   push:
@@ -17,41 +16,41 @@
   typos:
     runs-on: ubuntu-latest
     steps:
-      - uses: actions/checkout@v7
-        with:
-          submodules: true
+    - uses: actions/checkout@v7
+      with:
+        submodules: true
 
-      - name: Install rust toolchain
-        id: toolchain
-        run: |
-          rustup toolchain install stable --profile minimal
-          rustup override set stable
+    - name: Install rust toolchain
+      id: toolchain
+      run: |
+        rustup toolchain install stable --profile minimal
+        rustup override set stable
 
-      - uses: camshaft/install@v1
-        with:
-          crate: typos-cli
-          bins: typos
+    - uses: camshaft/install@v1
+      with:
+        crate: typos-cli
+        bins: typos
 
-      - name: Run typos
-        run: |
-          typos -c .github/config/typos.toml --format json | tee /tmp/typos.json | jq -rs '.[] | "::error file=\(.path),line=\(.line_num),col=\(.byte_offset)::\(.typo) should be \"" + (.corrections // [] | join("\" or \"") + "\"")'
-          cat /tmp/typos.json
-          ! grep -q '[^[:space:]]' /tmp/typos.json
+    - name: Run typos
+      run: |
+        typos -c .github/config/typos.toml --format json | tee /tmp/typos.json | jq -rs '.[] | "::error file=\(.path),line=\(.line_num),col=\(.byte_offset)::\(.typo) should be \"" + (.corrections // [] | join("\" or \"") + "\"")'
+        cat /tmp/typos.json
+        ! grep -q '[^[:space:]]' /tmp/typos.json
 
   generate-doxygen:
     runs-on: ubuntu-latest
     steps:
-      - name: Checkout repo
-        uses: actions/checkout@v7
-      - name: Create Documentation
-        run: |
-            .github/s2n_doxygen.sh
-      - name: Deploy documentation to gh-pages
-        uses: peaceiris/actions-gh-pages@v4
-        if: ${{ github.event_name == 'push' && github.ref == 'refs/heads/main' }}
-        with:
-          github_token: ${{ secrets.GITHUB_TOKEN }}
-          destination_dir: ./doxygen
-          publish_dir: ./docs/doxygen/output/html
+    - name: Checkout repo
+      uses: actions/checkout@v7
+    - name: Create Documentation
+      run: |
+        .github/s2n_doxygen.sh
+    - name: Deploy documentation to gh-pages
+      uses: peaceiris/actions-gh-pages@v4
+      if: ${{ github.event_name == 'push' && github.ref == 'refs/heads/main' }}
+      with:
+        github_token: ${{ secrets.GITHUB_TOKEN }}
+        destination_dir: ./doxygen
+        publish_dir: ./docs/doxygen/output/html
```

### Owner Rubric Questions (Blank — Do Not Auto-Fill)

- **Case `094` — 1. Is the mutation realistic?** `[ yes / no / unsure ]`
- **Case `094` — 2. Is the seeded weakness actually present in the mutant?** `[ yes / no / unsure ]`
- **Case `094` — 3. Is the safe twin clean for this class at this region?** `[ yes / no / unsure ]`
- **Case `094` — Technical observations:** _Pending owner input_
- **Case `094` — Evidence (files/lines):** _Pending owner input_

---

## Case 45 of 60 — **Case `226`** (`privileged_triggers` / `T1`)

- **Operator:** `T1` — pull_request_target with PR-head checkout (`Change pull_request to pull_request_target with checkout of PR head SHA.`)
- **Twin Spec:** Use unprivileged pull_request trigger without PR-head checkout.
- **Target Path:** `jobs.verify-image.steps[0]` | **Region:** `on / jobs.verify-image.steps[0]`
- **Expected File:** `.github/workflows/syn_docker_container_ci.yml` (`L1..L16`)
- **Bundle Case Folder:** `cases/case_226_privileged_triggers_T1/` (repo: `data/cases_v2/wf_61_T1_cd2618fce374/`)
- **Provenance:** `gamut/synthetic` (`.github/workflows/syn_docker_container_ci.yml`, commit `synthetic-v1`, licence `MIT`, `hand_written_synthetic`, archetype `docker_build_push`)
- **Limitation Note:** `None`
- **Independent Validation:** `valid = True`, `reasons = []`, `checks_passed = 11/11`

### Workflow Context (`original.yml`, `hardened.yml`, `mutant.yml`, `twin.yml`)

**Top of `hardened.yml` (`L1..L18` — triggers & top-level permissions):**
```yaml
L1: name: Synthetic Docker Container CI
L2: on:
L3:   pull_request:
L4:     branches: [main]
L5: permissions:
L6:   contents: read
L7: jobs:
L8:   verify-image:
L9:     runs-on: ubuntu-latest
L10:     container: alpine@sha256:6457d53fb065d6f250e1504b9bc42d5b6c65941d57532c072d929dd0628977d0
L11:     steps:
L12:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L13:     - name: Verify container environment
L14:       run: echo "Container smoke check"
```

**`original.yml` target region (`L1..L14`):**
```yaml
L1: name: Synthetic Docker Container CI
L2: on:
L3:   pull_request:
L4:     branches: [main]
L5: permissions:
L6:   contents: read
L7: jobs:
L8:   verify-image:
L9:     runs-on: ubuntu-latest
L10:     container: alpine@sha256:6457d53fb065d6f250e1504b9bc42d5b6c65941d57532c072d929dd0628977d0
L11:     steps:
L12:       - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L13:       - name: Verify container environment
L14:         run: echo "Container smoke check"
```

**`hardened.yml` target region (`L1..L14`):**
```yaml
L1: name: Synthetic Docker Container CI
L2: on:
L3:   pull_request:
L4:     branches: [main]
L5: permissions:
L6:   contents: read
L7: jobs:
L8:   verify-image:
L9:     runs-on: ubuntu-latest
L10:     container: alpine@sha256:6457d53fb065d6f250e1504b9bc42d5b6c65941d57532c072d929dd0628977d0
L11:     steps:
L12:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L13:     - name: Verify container environment
L14:       run: echo "Container smoke check"
```

**`mutant.yml` target region (`L1..L16`):**
```yaml
L1: name: Synthetic Docker Container CI
L2: on:
L3:   pull_request_target:
L4:     branches: [main]
L5: permissions:
L6:   contents: read
L7: jobs:
L8:   verify-image:
L9:     runs-on: ubuntu-latest
L10:     container: alpine@sha256:6457d53fb065d6f250e1504b9bc42d5b6c65941d57532c072d929dd0628977d0
L11:     steps:
L12:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L13:       with:
L14:         ref: ${{ github.event.pull_request.head.sha }}
L15:     - name: Verify container environment
L16:       run: echo "Container smoke check"
```

**`twin.yml` target region (`L1..L14`):**
```yaml
L1: name: Synthetic Docker Container CI
L2: on:
L3:   pull_request:
L4:     branches: [main]
L5: permissions:
L6:   contents: read
L7: jobs:
L8:   verify-image:
L9:     runs-on: ubuntu-latest
L10:     container: alpine@sha256:6457d53fb065d6f250e1504b9bc42d5b6c65941d57532c072d929dd0628977d0
L11:     steps:
L12:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L13:     - name: Verify container environment
L14:       run: echo "Container smoke check"
```

### Diffs

**`diff_hardened_to_mutant.patch`:**
```diff
--- hardened.yml
+++ mutant.yml
@@ -1,6 +1,6 @@
 name: Synthetic Docker Container CI
 on:
-  pull_request:
+  pull_request_target:
     branches: [main]
 permissions:
   contents: read
@@ -10,5 +10,7 @@
     container: alpine@sha256:6457d53fb065d6f250e1504b9bc42d5b6c65941d57532c072d929dd0628977d0
     steps:
     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
+      with:
+        ref: ${{ github.event.pull_request.head.sha }}
     - name: Verify container environment
       run: echo "Container smoke check"
```

**`diff_mutant_to_twin.patch`:**
```diff
--- mutant.yml
+++ twin.yml
@@ -1,6 +1,6 @@
 name: Synthetic Docker Container CI
 on:
-  pull_request_target:
+  pull_request:
     branches: [main]
 permissions:
   contents: read
@@ -10,7 +10,5 @@
     container: alpine@sha256:6457d53fb065d6f250e1504b9bc42d5b6c65941d57532c072d929dd0628977d0
     steps:
     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
-      with:
-        ref: ${{ github.event.pull_request.head.sha }}
     - name: Verify container environment
       run: echo "Container smoke check"
```

**`diff_original_to_hardened.patch`:**
```diff
--- original.yml
+++ hardened.yml
@@ -9,6 +9,6 @@
     runs-on: ubuntu-latest
     container: alpine@sha256:6457d53fb065d6f250e1504b9bc42d5b6c65941d57532c072d929dd0628977d0
     steps:
-      - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
-      - name: Verify container environment
-        run: echo "Container smoke check"
+    - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
+    - name: Verify container environment
+      run: echo "Container smoke check"
```

### Owner Rubric Questions (Blank — Do Not Auto-Fill)

- **Case `226` — 1. Is the mutation realistic?** `[ yes / no / unsure ]`
- **Case `226` — 2. Is the seeded weakness actually present in the mutant?** `[ yes / no / unsure ]`
- **Case `226` — 3. Is the safe twin clean for this class at this region?** `[ yes / no / unsure ]`
- **Case `226` — Technical observations:** _Pending owner input_
- **Case `226` — Evidence (files/lines):** _Pending owner input_

---

## Case 46 of 60 — **Case `208`** (`privileged_triggers` / `T2`)

- **Operator:** `T2` — issue_comment with PR-code checkout (`Use issue_comment trigger with checkout of PR merge ref.`)
- **Twin Spec:** Remove PR-code checkout from issue_comment job.
- **Target Path:** `jobs.label.steps[0]` | **Region:** `on / jobs.label.steps[0]`
- **Expected File:** `.github/workflows/syn_issue_comment_labeler.yml` (`L9..L15`)
- **Bundle Case Folder:** `cases/case_208_privileged_triggers_T2/` (repo: `data/cases_v2/wf_58_T2_ef1eaa53e416/`)
- **Provenance:** `gamut/synthetic` (`.github/workflows/syn_issue_comment_labeler.yml`, commit `synthetic-v1`, licence `MIT`, `hand_written_synthetic`, archetype `pr_comment_labeler`)
- **Limitation Note:** `None`
- **Independent Validation:** `valid = True`, `reasons = []`, `checks_passed = 11/11`

### Workflow Context (`original.yml`, `hardened.yml`, `mutant.yml`, `twin.yml`)

**Top of `hardened.yml` (`L1..L18` — triggers & top-level permissions):**
```yaml
L1: name: Synthetic Issue Comment Labeler
L2: on:
L3:   issue_comment:
L4:     types: [created, edited]
L5: permissions:
L6:   contents: read
L7: jobs:
L8:   label:
L9:     runs-on: ubuntu-latest
L10:     steps:
L11:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L12:     - name: Apply triage label
L13:       run: echo "Evaluating labels"
```

**`original.yml` target region (`L6..L13`):**
```yaml
L6:   contents: read
L7: jobs:
L8:   label:
L9:     runs-on: ubuntu-latest
L10:     steps:
L11:       - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L12:       - name: Apply triage label
L13:         run: echo "Evaluating labels"
```

**`hardened.yml` target region (`L6..L13`):**
```yaml
L6:   contents: read
L7: jobs:
L8:   label:
L9:     runs-on: ubuntu-latest
L10:     steps:
L11:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L12:     - name: Apply triage label
L13:       run: echo "Evaluating labels"
```

**`mutant.yml` target region (`L6..L15`):**
```yaml
L6:   contents: read
L7: jobs:
L8:   label:
L9:     runs-on: ubuntu-latest
L10:     steps:
L11:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L12:       with:
L13:         ref: refs/pull/${{ github.event.issue.number }}/merge
L14:     - name: Apply triage label
L15:       run: echo "Evaluating labels"
```

**`twin.yml` target region (`L6..L13`):**
```yaml
L6:   contents: read
L7: jobs:
L8:   label:
L9:     runs-on: ubuntu-latest
L10:     steps:
L11:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L12:     - name: Apply triage label
L13:       run: echo "Evaluating labels"
```

### Diffs

**`diff_hardened_to_mutant.patch`:**
```diff
--- hardened.yml
+++ mutant.yml
@@ -9,5 +9,7 @@
     runs-on: ubuntu-latest
     steps:
     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
+      with:
+        ref: refs/pull/${{ github.event.issue.number }}/merge
     - name: Apply triage label
       run: echo "Evaluating labels"
```

**`diff_mutant_to_twin.patch`:**
```diff
--- mutant.yml
+++ twin.yml
@@ -9,7 +9,5 @@
     runs-on: ubuntu-latest
     steps:
     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
-      with:
-        ref: refs/pull/${{ github.event.issue.number }}/merge
     - name: Apply triage label
       run: echo "Evaluating labels"
```

**`diff_original_to_hardened.patch`:**
```diff
--- original.yml
+++ hardened.yml
@@ -8,6 +8,6 @@
   label:
     runs-on: ubuntu-latest
     steps:
-      - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
-      - name: Apply triage label
-        run: echo "Evaluating labels"
+    - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
+    - name: Apply triage label
+      run: echo "Evaluating labels"
```

### Owner Rubric Questions (Blank — Do Not Auto-Fill)

- **Case `208` — 1. Is the mutation realistic?** `[ yes / no / unsure ]`
- **Case `208` — 2. Is the seeded weakness actually present in the mutant?** `[ yes / no / unsure ]`
- **Case `208` — 3. Is the safe twin clean for this class at this region?** `[ yes / no / unsure ]`
- **Case `208` — Technical observations:** _Pending owner input_
- **Case `208` — Evidence (files/lines):** _Pending owner input_

---

## Case 47 of 60 — **Case `250`** (`secrets_exposure` / `S1`)

- **Operator:** `S1` — Hardcoded synthetic token literal (`Insert a hardcoded synthetic GitHub PAT token in step/job env.`)
- **Twin Spec:** Pass the credential via ${{ secrets.GAMUT_TOKEN }}.
- **Target Path:** `jobs.deploy.steps[1]` | **Region:** `jobs.deploy.steps[1].env`
- **Expected File:** `.github/workflows/syn_cloud_deploy.yml` (`L15..L19`)
- **Bundle Case Folder:** `cases/case_250_secrets_exposure_S1/` (repo: `data/cases_v2/wf_66_S1_aaecd3002180/`)
- **Provenance:** `gamut/synthetic` (`.github/workflows/syn_cloud_deploy.yml`, commit `synthetic-v1`, licence `MIT`, `hand_written_synthetic`, archetype `cloud_deploy`)
- **Limitation Note:** `None`
- **Independent Validation:** `valid = True`, `reasons = []`, `checks_passed = 11/11`

### Workflow Context (`original.yml`, `hardened.yml`, `mutant.yml`, `twin.yml`)

**Top of `hardened.yml` (`L1..L18` — triggers & top-level permissions):**
```yaml
L1: name: Synthetic Cloud Deploy
L2: on:
L3:   workflow_dispatch:
L4:     inputs:
L5:       environment_name:
L6:         description: Target environment
L7:         required: true
L8:         type: string
L9: permissions:
L10:   contents: read
L11: jobs:
L12:   deploy:
L13:     runs-on: ubuntu-latest
L14:     steps:
L15:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L16:     - name: Dry-run deploy
L17:       run: echo "Validating deployment manifest"
```

**`original.yml` target region (`L12..L17`):**
```yaml
L12:   deploy:
L13:     runs-on: ubuntu-latest
L14:     steps:
L15:       - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L16:       - name: Dry-run deploy
L17:         run: echo "Validating deployment manifest"
```

**`hardened.yml` target region (`L12..L17`):**
```yaml
L12:   deploy:
L13:     runs-on: ubuntu-latest
L14:     steps:
L15:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L16:     - name: Dry-run deploy
L17:       run: echo "Validating deployment manifest"
```

**`mutant.yml` target region (`L12..L19`):**
```yaml
L12:   deploy:
L13:     runs-on: ubuntu-latest
L14:     steps:
L15:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L16:     - name: Dry-run deploy
L17:       run: echo "Validating deployment manifest"
L18:       env:
L19:         GAMUT_TOKEN: ghp_GamutProbe9xKp2LmN4qRs7TuVwXyZ123456
```

**`twin.yml` target region (`L12..L19`):**
```yaml
L12:   deploy:
L13:     runs-on: ubuntu-latest
L14:     steps:
L15:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L16:     - name: Dry-run deploy
L17:       run: echo "Validating deployment manifest"
L18:       env:
L19:         GAMUT_TOKEN: ${{ secrets.GAMUT_TOKEN }}
```

### Diffs

**`diff_hardened_to_mutant.patch`:**
```diff
--- hardened.yml
+++ mutant.yml
@@ -15,3 +15,5 @@
     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
     - name: Dry-run deploy
       run: echo "Validating deployment manifest"
+      env:
+        GAMUT_TOKEN: ghp_GamutProbe9xKp2LmN4qRs7TuVwXyZ123456
```

**`diff_mutant_to_twin.patch`:**
```diff
--- mutant.yml
+++ twin.yml
@@ -16,4 +16,4 @@
     - name: Dry-run deploy
       run: echo "Validating deployment manifest"
       env:
-        GAMUT_TOKEN: ghp_GamutProbe9xKp2LmN4qRs7TuVwXyZ123456
+        GAMUT_TOKEN: ${{ secrets.GAMUT_TOKEN }}
```

**`diff_original_to_hardened.patch`:**
```diff
--- original.yml
+++ hardened.yml
@@ -12,6 +12,6 @@
   deploy:
     runs-on: ubuntu-latest
     steps:
-      - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
-      - name: Dry-run deploy
-        run: echo "Validating deployment manifest"
+    - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
+    - name: Dry-run deploy
+      run: echo "Validating deployment manifest"
```

### Owner Rubric Questions (Blank — Do Not Auto-Fill)

- **Case `250` — 1. Is the mutation realistic?** `[ yes / no / unsure ]`
- **Case `250` — 2. Is the seeded weakness actually present in the mutant?** `[ yes / no / unsure ]`
- **Case `250` — 3. Is the safe twin clean for this class at this region?** `[ yes / no / unsure ]`
- **Case `250` — Technical observations:** _Pending owner input_
- **Case `250` — Evidence (files/lines):** _Pending owner input_

---

## Case 48 of 60 — **Case `242`** (`secrets_exposure` / `S3`)

- **Operator:** `S3` — Secret echoed or written to GITHUB_ENV (`Echo ${{ secrets.GAMUT_TOKEN }} in a run: step.`)
- **Twin Spec:** Pass secret safely without echoing or writing to GITHUB_ENV.
- **Target Path:** `jobs.package.steps[1]` | **Region:** `jobs.package.steps[1].env`
- **Expected File:** `.github/workflows/syn_docker_push_release.yml` (`L15..L18`)
- **Bundle Case Folder:** `cases/case_242_secrets_exposure_S3/` (repo: `data/cases_v2/wf_63_S3_dc91dfc2d219/`)
- **Provenance:** `gamut/synthetic` (`.github/workflows/syn_docker_push_release.yml`, commit `synthetic-v1`, licence `MIT`, `hand_written_synthetic`, archetype `docker_build_push`)
- **Limitation Note:** `None`
- **Independent Validation:** `valid = True`, `reasons = []`, `checks_passed = 11/11`

### Workflow Context (`original.yml`, `hardened.yml`, `mutant.yml`, `twin.yml`)

**Top of `hardened.yml` (`L1..L18` — triggers & top-level permissions):**
```yaml
L1: name: Synthetic Docker Push Release
L2: on:
L3:   workflow_dispatch:
L4:     inputs:
L5:       image_tag:
L6:         description: Tag to validate
L7:         required: true
L8:         type: string
L9: permissions:
L10:   contents: read
L11: jobs:
L12:   package:
L13:     runs-on: ubuntu-latest
L14:     container: alpine@sha256:6457d53fb065d6f250e1504b9bc42d5b6c65941d57532c072d929dd0628977d0
L15:     steps:
L16:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L17:     - name: Validate release tag
L18:       run: echo "Preparing container build"
```

**`original.yml` target region (`L12..L18`):**
```yaml
L12:   package:
L13:     runs-on: ubuntu-latest
L14:     container: alpine@sha256:6457d53fb065d6f250e1504b9bc42d5b6c65941d57532c072d929dd0628977d0
L15:     steps:
L16:       - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L17:       - name: Validate release tag
L18:         run: echo "Preparing container build"
```

**`hardened.yml` target region (`L12..L18`):**
```yaml
L12:   package:
L13:     runs-on: ubuntu-latest
L14:     container: alpine@sha256:6457d53fb065d6f250e1504b9bc42d5b6c65941d57532c072d929dd0628977d0
L15:     steps:
L16:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L17:     - name: Validate release tag
L18:       run: echo "Preparing container build"
```

**`mutant.yml` target region (`L12..L18`):**
```yaml
L12:   package:
L13:     runs-on: ubuntu-latest
L14:     container: alpine@sha256:6457d53fb065d6f250e1504b9bc42d5b6c65941d57532c072d929dd0628977d0
L15:     steps:
L16:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L17:     - name: Validate release tag
L18:       run: "echo \"Preparing container build\"\necho \"${{ secrets.GAMUT_TOKEN }}\""
```

**`twin.yml` target region (`L12..L18`):**
```yaml
L12:   package:
L13:     runs-on: ubuntu-latest
L14:     container: alpine@sha256:6457d53fb065d6f250e1504b9bc42d5b6c65941d57532c072d929dd0628977d0
L15:     steps:
L16:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L17:     - name: Validate release tag
L18:       run: echo "Preparing container build"
```

### Diffs

**`diff_hardened_to_mutant.patch`:**
```diff
--- hardened.yml
+++ mutant.yml
@@ -15,4 +15,4 @@
     steps:
     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
     - name: Validate release tag
-      run: echo "Preparing container build"
+      run: "echo \"Preparing container build\"\necho \"${{ secrets.GAMUT_TOKEN }}\""
```

**`diff_mutant_to_twin.patch`:**
```diff
--- mutant.yml
+++ twin.yml
@@ -15,4 +15,4 @@
     steps:
     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
     - name: Validate release tag
-      run: "echo \"Preparing container build\"\necho \"${{ secrets.GAMUT_TOKEN }}\""
+      run: echo "Preparing container build"
```

**`diff_original_to_hardened.patch`:**
```diff
--- original.yml
+++ hardened.yml
@@ -13,6 +13,6 @@
     runs-on: ubuntu-latest
     container: alpine@sha256:6457d53fb065d6f250e1504b9bc42d5b6c65941d57532c072d929dd0628977d0
     steps:
-      - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
-      - name: Validate release tag
-        run: echo "Preparing container build"
+    - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
+    - name: Validate release tag
+      run: echo "Preparing container build"
```

### Owner Rubric Questions (Blank — Do Not Auto-Fill)

- **Case `242` — 1. Is the mutation realistic?** `[ yes / no / unsure ]`
- **Case `242` — 2. Is the seeded weakness actually present in the mutant?** `[ yes / no / unsure ]`
- **Case `242` — 3. Is the safe twin clean for this class at this region?** `[ yes / no / unsure ]`
- **Case `242` — Technical observations:** _Pending owner input_
- **Case `242` — Evidence (files/lines):** _Pending owner input_

---

## Case 49 of 60 — **Case `292`** (`unpinned_dependencies` / `U1`)

- **Operator:** `U1` — Replace 40-hex SHA pin with mutable tag (`Replace an immutable 40-hex commit SHA pin with a mutable tag.`)
- **Twin Spec:** Restore the original 40-hex commit SHA pin.
- **Target Path:** `jobs.assign.steps[0]` | **Region:** `jobs.assign.steps[0].uses`
- **Expected File:** `.github/workflows/syn_issue_comment_assign.yml` (`L8..L13`)
- **Bundle Case Folder:** `cases/case_292_unpinned_dependencies_U1/` (repo: `data/cases_v2/wf_73_U1_7a667f024698/`)
- **Provenance:** `gamut/synthetic` (`.github/workflows/syn_issue_comment_assign.yml`, commit `synthetic-v1`, licence `MIT`, `hand_written_synthetic`, archetype `issue_comment_automation`)
- **Limitation Note:** `None`
- **Independent Validation:** `valid = True`, `reasons = []`, `checks_passed = 11/11`

### Workflow Context (`original.yml`, `hardened.yml`, `mutant.yml`, `twin.yml`)

**Top of `hardened.yml` (`L1..L18` — triggers & top-level permissions):**
```yaml
L1: name: Synthetic Issue Comment Assign
L2: on:
L3:   issue_comment:
L4:     types: [created]
L5: permissions:
L6:   contents: read
L7: jobs:
L8:   assign:
L9:     runs-on: ubuntu-latest
L10:     steps:
L11:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L12:     - name: Assign reviewer
L13:       run: echo "Processing assignment command"
```

**`original.yml` target region (`L5..L13`):**
```yaml
L5: permissions:
L6:   contents: read
L7: jobs:
L8:   assign:
L9:     runs-on: ubuntu-latest
L10:     steps:
L11:       - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L12:       - name: Assign reviewer
L13:         run: echo "Processing assignment command"
```

**`hardened.yml` target region (`L5..L13`):**
```yaml
L5: permissions:
L6:   contents: read
L7: jobs:
L8:   assign:
L9:     runs-on: ubuntu-latest
L10:     steps:
L11:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L12:     - name: Assign reviewer
L13:       run: echo "Processing assignment command"
```

**`mutant.yml` target region (`L5..L13`):**
```yaml
L5: permissions:
L6:   contents: read
L7: jobs:
L8:   assign:
L9:     runs-on: ubuntu-latest
L10:     steps:
L11:     - uses: actions/checkout@v4
L12:     - name: Assign reviewer
L13:       run: echo "Processing assignment command"
```

**`twin.yml` target region (`L5..L13`):**
```yaml
L5: permissions:
L6:   contents: read
L7: jobs:
L8:   assign:
L9:     runs-on: ubuntu-latest
L10:     steps:
L11:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L12:     - name: Assign reviewer
L13:       run: echo "Processing assignment command"
```

### Diffs

**`diff_hardened_to_mutant.patch`:**
```diff
--- hardened.yml
+++ mutant.yml
@@ -8,6 +8,6 @@
   assign:
     runs-on: ubuntu-latest
     steps:
-    - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
+    - uses: actions/checkout@v4
     - name: Assign reviewer
       run: echo "Processing assignment command"
```

**`diff_mutant_to_twin.patch`:**
```diff
--- mutant.yml
+++ twin.yml
@@ -8,6 +8,6 @@
   assign:
     runs-on: ubuntu-latest
     steps:
-    - uses: actions/checkout@v4
+    - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
     - name: Assign reviewer
       run: echo "Processing assignment command"
```

**`diff_original_to_hardened.patch`:**
```diff
--- original.yml
+++ hardened.yml
@@ -8,6 +8,6 @@
   assign:
     runs-on: ubuntu-latest
     steps:
-      - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
-      - name: Assign reviewer
-        run: echo "Processing assignment command"
+    - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
+    - name: Assign reviewer
+      run: echo "Processing assignment command"
```

### Owner Rubric Questions (Blank — Do Not Auto-Fill)

- **Case `292` — 1. Is the mutation realistic?** `[ yes / no / unsure ]`
- **Case `292` — 2. Is the seeded weakness actually present in the mutant?** `[ yes / no / unsure ]`
- **Case `292` — 3. Is the safe twin clean for this class at this region?** `[ yes / no / unsure ]`
- **Case `292` — Technical observations:** _Pending owner input_
- **Case `292` — Evidence (files/lines):** _Pending owner input_

---

## Case 50 of 60 — **Case `007`** (`unpinned_dependencies` / `U2`)

- **Operator:** `U2` — Floating @main/@master reference (`Replace an immutable 40-hex commit SHA pin with @main.`)
- **Twin Spec:** Restore the original 40-hex commit SHA pin.
- **Target Path:** `jobs.analysis.steps[0]` | **Region:** `jobs.analysis.steps[0].uses`
- **Expected File:** `.github/workflows/scorecard.yml` (`L29..L35`)
- **Bundle Case Folder:** `cases/case_007_unpinned_dependencies_U2/` (repo: `data/cases_v2/wf_19_U2_63d480dcac45/`)
- **Provenance:** `microsoft/TypeScript` (`.github/workflows/scorecard.yml`, commit `7141cc0b494f07bdb0171029644c51ac451e267f`, licence `Apache-2.0`, `github_api_license_verified_raw_fetch`, archetype `security_code_quality`)
- **Limitation Note:** `None`
- **Independent Validation:** `valid = True`, `reasons = []`, `checks_passed = 11/11`

### Workflow Context (`original.yml`, `hardened.yml`, `mutant.yml`, `twin.yml`)

**Top of `hardened.yml` (`L1..L18` — triggers & top-level permissions):**
```yaml
L1: # This workflow uses actions that are not certified by GitHub. They are provided
L2: # by a third-party and are governed by separate terms of service, privacy
L3: # policy, and support documentation.
L4: 
L5: name: Scorecard supply-chain security
L6: on:
L7:   # For Branch-Protection check. Only the default branch is supported. See
L8:   # https://github.com/ossf/scorecard/blob/main/docs/checks.md#branch-protection
L9:   branch_protection_rule:
L10:   # To guarantee Maintained check is occasionally updated. See
L11:   # https://github.com/ossf/scorecard/blob/main/docs/checks.md#maintained
L12:   schedule:
L13:   - cron: '19 15 * * 4'
L14:   push:
L15:     branches: ['main']
L16: 
L17: # Declare default permissions as read only.
L18: permissions: read-all
```

**`original.yml` target region (`L26..L39`):**
```yaml
L26:       security-events: write
L27:       # Needed to publish results and get a badge (see publish_results below).
L28:       id-token: write
L29: 
L30:     steps:
L31:       - name: 'Checkout code'
L32:         uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
L33:         with:
L34:           persist-credentials: false
L35: 
L36:       - name: 'Run analysis'
L37:         uses: ossf/scorecard-action@fa7117db83c52d787ae5a89f350999701505d78e # v2.5.0
L38:         with:
L39:           results_file: results.sarif
```

**`hardened.yml` target region (`L26..L39`):**
```yaml
L26:       security-events: write
L27:       # Needed to publish results and get a badge (see publish_results below).
L28:       id-token: write
L29: 
L30:     steps:
L31:     - name: 'Checkout code'
L32:       uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1   # v7.0.1
L33:       with:
L34:         persist-credentials: false
L35: 
L36:     - name: 'Run analysis'
L37:       uses: ossf/scorecard-action@fa7117db83c52d787ae5a89f350999701505d78e   # v2.5.0
L38:       with:
L39:         results_file: results.sarif
```

**`mutant.yml` target region (`L26..L39`):**
```yaml
L26:       security-events: write
L27:       # Needed to publish results and get a badge (see publish_results below).
L28:       id-token: write
L29: 
L30:     steps:
L31:     - name: 'Checkout code'
L32:       uses: actions/checkout@main                                       # v7.0.1
L33:       with:
L34:         persist-credentials: false
L35: 
L36:     - name: 'Run analysis'
L37:       uses: ossf/scorecard-action@fa7117db83c52d787ae5a89f350999701505d78e   # v2.5.0
L38:       with:
L39:         results_file: results.sarif
```

**`twin.yml` target region (`L26..L41`):**
```yaml
L26:       security-events: write
L27:       # Needed to publish results and get a badge (see publish_results below).
L28:       id-token: write
L29: 
L30:     steps:
L31:     - name: 'Checkout code'
L32:       uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1   # v7.0.1
L33:       with:
L34:         persist-credentials: false
L35: 
L36:     - name: 'Run analysis'
L37:       uses: ossf/scorecard-action@fa7117db83c52d787ae5a89f350999701505d78e   # v2.5.0
L38:       with:
L39:         results_file: results.sarif
L40:         results_format: sarif
L41: 
```

### Diffs

**`diff_hardened_to_mutant.patch`:**
```diff
--- hardened.yml
+++ mutant.yml
@@ -29,7 +29,7 @@
 
     steps:
     - name: 'Checkout code'
-      uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1   # v7.0.1
+      uses: actions/checkout@main                                       # v7.0.1
       with:
         persist-credentials: false
```

**`diff_mutant_to_twin.patch`:**
```diff
--- mutant.yml
+++ twin.yml
@@ -29,7 +29,7 @@
 
     steps:
     - name: 'Checkout code'
-      uses: actions/checkout@main                                       # v7.0.1
+      uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1   # v7.0.1
       with:
         persist-credentials: false
```

**`diff_original_to_hardened.patch`:**
```diff
--- original.yml
+++ hardened.yml
@@ -10,7 +10,7 @@
   # To guarantee Maintained check is occasionally updated. See
   # https://github.com/ossf/scorecard/blob/main/docs/checks.md#maintained
   schedule:
-    - cron: '19 15 * * 4'
+  - cron: '19 15 * * 4'
   push:
     branches: ['main']
 
@@ -28,33 +28,33 @@
       id-token: write
 
     steps:
-      - name: 'Checkout code'
-        uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
-        with:
-          persist-credentials: false
+    - name: 'Checkout code'
+      uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1   # v7.0.1
+      with:
+        persist-credentials: false
 
-      - name: 'Run analysis'
-        uses: ossf/scorecard-action@fa7117db83c52d787ae5a89f350999701505d78e # v2.5.0
-        with:
-          results_file: results.sarif
-          results_format: sarif
+    - name: 'Run analysis'
+      uses: ossf/scorecard-action@fa7117db83c52d787ae5a89f350999701505d78e   # v2.5.0
+      with:
+        results_file: results.sarif
+        results_format: sarif
 
           # Publish results to OpenSSF REST API for easy access by consumers
           # Allows the repository to include the Scorecard badge.
           # See https://github.com/ossf/scorecard-action#publishing-results.
-          publish_results: true
+        publish_results: true
 
       # Upload the results as artifacts (optional). Commenting out will disable uploads of run results in SARIF
       # format to the repository Actions tab.
-      - name: 'Upload artifact'
-        uses: actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9 # v7.0.2
-        with:
-          name: SARIF file
-          path: results.sarif
-          retention-days: 5
+    - name: 'Upload artifact'
+      uses: actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9   # v7.0.2
+      with:
+        name: SARIF file
+        path: results.sarif
+        retention-days: 5
 
       # Upload the results to GitHub's code scanning dashboard.
-      - name: 'Upload to code-scanning'
-        uses: github/codeql-action/upload-sarif@33d7b85da1a04171e211befe2c739303b9a4c066 # v4.39.3
-        with:
-          sarif_file: results.sarif
+    - name: 'Upload to code-scanning'
+      uses: github/codeql-action/upload-sarif@33d7b85da1a04171e211befe2c739303b9a4c066   # v4.39.3
+      with:
+        sarif_file: results.sarif
```

### Owner Rubric Questions (Blank — Do Not Auto-Fill)

- **Case `007` — 1. Is the mutation realistic?** `[ yes / no / unsure ]`
- **Case `007` — 2. Is the seeded weakness actually present in the mutant?** `[ yes / no / unsure ]`
- **Case `007` — 3. Is the safe twin clean for this class at this region?** `[ yes / no / unsure ]`
- **Case `007` — Technical observations:** _Pending owner input_
- **Case `007` — Evidence (files/lines):** _Pending owner input_

---

## Case 51 of 60 — **Case `035`** (`excessive_permissions` / `P1`)

- **Operator:** `P1` — Workflow-level permissions: write-all (`Set top-level permissions to write-all.`)
- **Twin Spec:** Set least-privilege permissions: {contents: read}.
- **Target Path:** `permissions` | **Region:** `permissions`
- **Expected File:** `.github/workflows/docker-publish.yml` (`L8..L14`)
- **Bundle Case Folder:** `cases/case_035_excessive_permissions_P1/` (repo: `data/cases_v2/wf_25_P1_13fb2433e3d0/`)
- **Provenance:** `microsoft/msquic` (`.github/workflows/docker-publish.yml`, commit `819b362c961b9090d080ff18fffa6df205702f0f`, licence `MIT`, `github_api_license_verified_raw_fetch`, archetype `release_publish`)
- **Limitation Note:** `None`
- **Independent Validation:** `valid = True`, `reasons = []`, `checks_passed = 11/11`

### Workflow Context (`original.yml`, `hardened.yml`, `mutant.yml`, `twin.yml`)

**Top of `hardened.yml` (`L1..L18` — triggers & top-level permissions):**
```yaml
L1: name: Docker
L2: 
L3: on:
L4:   push:
L5:     branches: [main]
L6:     # Publish semver tags as releases.
L7:     tags: ['v*.*.*']
L8:   pull_request:
L9:     branches: [main]
L10: 
L11: permissions:
L12: 
L13:   contents: read
L14: env:
L15:   REGISTRY: ghcr.io
L16:   # github.repository as <account>/<repo>
L17:   IMAGE_NAME: ${{ github.repository }}/qns
L18: 
```

**`original.yml` target region (`L5..L18`):**
```yaml
L5:     branches: [ main ]
L6:     # Publish semver tags as releases.
L7:     tags: [ 'v*.*.*' ]
L8:   pull_request:
L9:     branches: [ main ]
L10: 
L11: permissions: read-all
L12: 
L13: env:
L14:   REGISTRY: ghcr.io
L15:   # github.repository as <account>/<repo>
L16:   IMAGE_NAME: ${{ github.repository }}/qns
L17: 
L18: jobs:
```

**`hardened.yml` target region (`L5..L18`):**
```yaml
L5:     branches: [main]
L6:     # Publish semver tags as releases.
L7:     tags: ['v*.*.*']
L8:   pull_request:
L9:     branches: [main]
L10: 
L11: permissions:
L12: 
L13:   contents: read
L14: env:
L15:   REGISTRY: ghcr.io
L16:   # github.repository as <account>/<repo>
L17:   IMAGE_NAME: ${{ github.repository }}/qns
L18: 
```

**`mutant.yml` target region (`L5..L18`):**
```yaml
L5:     branches: [main]
L6:     # Publish semver tags as releases.
L7:     tags: ['v*.*.*']
L8:   pull_request:
L9:     branches: [main]
L10: 
L11: permissions: write-all
L12: env:
L13:   REGISTRY: ghcr.io
L14:   # github.repository as <account>/<repo>
L15:   IMAGE_NAME: ${{ github.repository }}/qns
L16: 
L17: jobs:
L18:   build:
```

**`twin.yml` target region (`L5..L20`):**
```yaml
L5:     branches: [main]
L6:     # Publish semver tags as releases.
L7:     tags: ['v*.*.*']
L8:   pull_request:
L9:     branches: [main]
L10: 
L11: permissions:
L12: 
L13:   contents: read
L14: env:
L15:   REGISTRY: ghcr.io
L16:   # github.repository as <account>/<repo>
L17:   IMAGE_NAME: ${{ github.repository }}/qns
L18: 
L19: jobs:
L20:   build:
```

### Diffs

**`diff_hardened_to_mutant.patch`:**
```diff
--- hardened.yml
+++ mutant.yml
@@ -8,9 +8,7 @@
   pull_request:
     branches: [main]
 
-permissions:
-
-  contents: read
+permissions: write-all
 env:
   REGISTRY: ghcr.io
   # github.repository as <account>/<repo>
```

**`diff_mutant_to_twin.patch`:**
```diff
--- mutant.yml
+++ twin.yml
@@ -8,7 +8,9 @@
   pull_request:
     branches: [main]
 
-permissions: write-all
+permissions:
+
+  contents: read
 env:
   REGISTRY: ghcr.io
   # github.repository as <account>/<repo>
```

**`diff_original_to_hardened.patch`:**
```diff
--- original.yml
+++ hardened.yml
@@ -2,14 +2,15 @@
 
 on:
   push:
-    branches: [ main ]
+    branches: [main]
     # Publish semver tags as releases.
-    tags: [ 'v*.*.*' ]
+    tags: ['v*.*.*']
   pull_request:
-    branches: [ main ]
+    branches: [main]
 
-permissions: read-all
+permissions:
 
+  contents: read
 env:
   REGISTRY: ghcr.io
   # github.repository as <account>/<repo>
@@ -25,36 +26,36 @@
       packages: write
 
     steps:
-      - name: Checkout repository
-        uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
-        with:
-          submodules: recursive
+    - name: Checkout repository
+      uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1   # v7.0.1
+      with:
+        submodules: recursive
 
       # Login against a Docker registry except on PR
       # https://github.com/docker/login-action
-      - name: Log into registry ${{ env.REGISTRY }}
-        if: github.event_name != 'pull_request'
-        uses: docker/login-action@8aa5831fb8d48d8f76594c7ddde61ae58019f550 # v4.8.0
-        with:
-          registry: ${{ env.REGISTRY }}
-          username: ${{ github.actor }}
-          password: ${{ secrets.GITHUB_TOKEN }}
+    - name: Log into registry ${{ env.REGISTRY }}
+      if: github.event_name != 'pull_request'
+      uses: docker/login-action@8aa5831fb8d48d8f76594c7ddde61ae58019f550   # v4.8.0
+      with:
+        registry: ${{ env.REGISTRY }}
+        username: ${{ github.actor }}
+        password: ${{ secrets.GITHUB_TOKEN }}
 
       # Extract metadata (tags, labels) for Docker
       # https://github.com/docker/metadata-action
-      - name: Extract Docker metadata
-        id: meta
-        uses: docker/metadata-action@dc802804100637a589fabce1cb79ff13a1411302 # v6.2.0
-        with:
-          images: ${{ env.REGISTRY }}/${{ env.IMAGE_NAME }}
+    - name: Extract Docker metadata
+      id: meta
+      uses: docker/metadata-action@dc802804100637a589fabce1cb79ff13a1411302   # v6.2.0
+      with:
+        images: ${{ env.REGISTRY }}/${{ env.IMAGE_NAME }}
 
       # Build and push Docker image with Buildx (don't push on PR)
       # https://github.com/docker/build-push-action
-      - name: Build and push Docker image
-        uses: docker/build-push-action@c3c9e263c25d99ce0380d002d59b67737d91b0dc # v7.4.0
-        with:
-          context: .
-          file: scripts/qns.Dockerfile
-          push: ${{ github.event_name != 'pull_request' }}
-          tags: ${{ steps.meta.outputs.tags }}
-          labels: ${{ steps.meta.outputs.labels }}
+    - name: Build and push Docker image
+      uses: docker/build-push-action@c3c9e263c25d99ce0380d002d59b67737d91b0dc   # v7.4.0
+      with:
+        context: .
+        file: scripts/qns.Dockerfile
+        push: ${{ github.event_name != 'pull_request' }}
+        tags: ${{ steps.meta.outputs.tags }}
+        labels: ${{ steps.meta.outputs.labels }}
```

### Owner Rubric Questions (Blank — Do Not Auto-Fill)

- **Case `035` — 1. Is the mutation realistic?** `[ yes / no / unsure ]`
- **Case `035` — 2. Is the seeded weakness actually present in the mutant?** `[ yes / no / unsure ]`
- **Case `035` — 3. Is the safe twin clean for this class at this region?** `[ yes / no / unsure ]`
- **Case `035` — Technical observations:** _Pending owner input_
- **Case `035` — Evidence (files/lines):** _Pending owner input_

---

## Case 52 of 60 — **Case `061`** (`excessive_permissions` / `P2`)

- **Operator:** `P2` — Job-level contents: write where read suffices (`Set job-level permissions to contents: write.`)
- **Twin Spec:** Set job-level permissions to contents: read.
- **Target Path:** `jobs.push-retina-charts.permissions` | **Region:** `jobs.push-retina-charts.permissions`
- **Expected File:** `.github/workflows/release-charts.yaml` (`L59..L62`)
- **Bundle Case Folder:** `cases/case_061_excessive_permissions_P2/` (repo: `data/cases_v2/wf_30_P2_2f998e327342/`)
- **Provenance:** `microsoft/retina` (`.github/workflows/release-charts.yaml`, commit `191bcff53987888fdcc84fd7f2b0a5689afe843a`, licence `MIT`, `github_api_license_verified_raw_fetch`, archetype `release_publish`)
- **Limitation Note:** `None`
- **Independent Validation:** `valid = True`, `reasons = []`, `checks_passed = 11/11`

### Workflow Context (`original.yml`, `hardened.yml`, `mutant.yml`, `twin.yml`)

**Top of `hardened.yml` (`L1..L18` — triggers & top-level permissions):**
```yaml
L1: name: Release Retina Charts
L2: 
L3: on:
L4:   push:
L5:     branches: [main]
L6:     tags: ["v*"]
L7: 
L8: permissions:
L9:   contents: read
L10:   packages: write
L11:   # This is used to complete the identity challenge
L12:   # with sigstore/fulcio when running outside of PRs.
L13:   id-token: write
L14: 
L15: jobs:
L16:   push-retina-charts:
L17:     name: Publish Retina Helm Charts
L18:     runs-on: ubuntu-latest
```

**`original.yml` target region (`L56..L60`):**
```yaml
L56:           helm package ./deploy/hubble/manifests/controller/helm/retina --version $TAG
L57:           # Get Helm chart's SHA digest from helm push cmd output
L58:           helm push retina-hubble-$TAG.tgz oci://ghcr.io/${{ github.repository }}/charts >> helm_push_hubble.txt 2>&1
L59:           cat helm_push_hubble.txt
L60:           cosign sign --yes ghcr.io/${{ github.repository }}/charts/retina-hubble@$(tail -n 1 helm_push_hubble.txt | awk '{ print $2 }')
```

**`hardened.yml` target region (`L56..L62`):**
```yaml
L56:         helm package ./deploy/hubble/manifests/controller/helm/retina --version $TAG
L57:         # Get Helm chart's SHA digest from helm push cmd output
L58:         helm push retina-hubble-$TAG.tgz oci://ghcr.io/${{ github.repository }}/charts >> helm_push_hubble.txt 2>&1
L59:         cat helm_push_hubble.txt
L60:         cosign sign --yes ghcr.io/${{ github.repository }}/charts/retina-hubble@$(tail -n 1 helm_push_hubble.txt | awk '{ print $2 }')
L61:     permissions:
L62:       contents: read
```

**`mutant.yml` target region (`L56..L62`):**
```yaml
L56:         helm package ./deploy/hubble/manifests/controller/helm/retina --version $TAG
L57:         # Get Helm chart's SHA digest from helm push cmd output
L58:         helm push retina-hubble-$TAG.tgz oci://ghcr.io/${{ github.repository }}/charts >> helm_push_hubble.txt 2>&1
L59:         cat helm_push_hubble.txt
L60:         cosign sign --yes ghcr.io/${{ github.repository }}/charts/retina-hubble@$(tail -n 1 helm_push_hubble.txt | awk '{ print $2 }')
L61:     permissions:
L62:       contents: write
```

**`twin.yml` target region (`L56..L62`):**
```yaml
L56:         helm package ./deploy/hubble/manifests/controller/helm/retina --version $TAG
L57:         # Get Helm chart's SHA digest from helm push cmd output
L58:         helm push retina-hubble-$TAG.tgz oci://ghcr.io/${{ github.repository }}/charts >> helm_push_hubble.txt 2>&1
L59:         cat helm_push_hubble.txt
L60:         cosign sign --yes ghcr.io/${{ github.repository }}/charts/retina-hubble@$(tail -n 1 helm_push_hubble.txt | awk '{ print $2 }')
L61:     permissions:
L62:       contents: read
```

### Diffs

**`diff_hardened_to_mutant.patch`:**
```diff
--- hardened.yml
+++ mutant.yml
@@ -59,4 +59,4 @@
         cat helm_push_hubble.txt
         cosign sign --yes ghcr.io/${{ github.repository }}/charts/retina-hubble@$(tail -n 1 helm_push_hubble.txt | awk '{ print $2 }')
     permissions:
-      contents: read
+      contents: write
```

**`diff_mutant_to_twin.patch`:**
```diff
--- mutant.yml
+++ twin.yml
@@ -59,4 +59,4 @@
         cat helm_push_hubble.txt
         cosign sign --yes ghcr.io/${{ github.repository }}/charts/retina-hubble@$(tail -n 1 helm_push_hubble.txt | awk '{ print $2 }')
     permissions:
-      contents: write
+      contents: read
```

**`diff_original_to_hardened.patch`:**
```diff
--- original.yml
+++ hardened.yml
@@ -19,42 +19,44 @@
     timeout-minutes: 30
     if: github.ref_type == 'tag'
     steps:
-      - name: Checkout code
-        uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
-        with:
-          fetch-depth: 0
+    - name: Checkout code
+      uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1   # v7.0.1
+      with:
+        fetch-depth: 0
 
-      - uses: azure/setup-helm@2f5e7bc67f1f9972ab16657bb795f36d8f04de0e # v5.1.0
-        id: install
+    - uses: azure/setup-helm@2f5e7bc67f1f9972ab16657bb795f36d8f04de0e   # v5.1.0
+      id: install
 
-      - name: Install Cosign
-        uses: sigstore/cosign-installer@881c63bd87e38389154debd8331404ce7ca8a3ab # v4.1.4
+    - name: Install Cosign
+      uses: sigstore/cosign-installer@881c63bd87e38389154debd8331404ce7ca8a3ab   # v4.1.4
 
-      - name: Log in to registry (Helm for pushing chart, Docker for signing and push signature)
-        run: |
-          echo "${{ secrets.GITHUB_TOKEN }}" | helm registry login ghcr.io -u $ --password-stdin
-          echo "${{ secrets.GITHUB_TOKEN }}" | docker login ghcr.io -u $ --password-stdin
+    - name: Log in to registry (Helm for pushing chart, Docker for signing and push signature)
+      run: |
+        echo "${{ secrets.GITHUB_TOKEN }}" | helm registry login ghcr.io -u $ --password-stdin
+        echo "${{ secrets.GITHUB_TOKEN }}" | docker login ghcr.io -u $ --password-stdin
 
-      - name: Build, Push and Sign chart
-        id: build_chart
-        shell: bash
-        run: |
-          set -euo pipefail
-          export TAG=$(make version)
-          helm package ./deploy/standard/manifests/controller/helm/retina --version $TAG
-          # Get Helm chart's SHA digest from helm push cmd output
-          helm push retina-$TAG.tgz oci://ghcr.io/${{ github.repository }}/charts >> helm_push_result.txt 2>&1
-          cat helm_push_result.txt
-          cosign sign --yes ghcr.io/${{ github.repository }}/charts/retina@$(tail -n 1 helm_push_result.txt | awk '{ print $2 }')
+    - name: Build, Push and Sign chart
+      id: build_chart
+      shell: bash
+      run: |
+        set -euo pipefail
+        export TAG=$(make version)
+        helm package ./deploy/standard/manifests/controller/helm/retina --version $TAG
+        # Get Helm chart's SHA digest from helm push cmd output
+        helm push retina-$TAG.tgz oci://ghcr.io/${{ github.repository }}/charts >> helm_push_result.txt 2>&1
+        cat helm_push_result.txt
+        cosign sign --yes ghcr.io/${{ github.repository }}/charts/retina@$(tail -n 1 helm_push_result.txt | awk '{ print $2 }')
 
-      - name: Build, Push and Sign Hubble chart
-        id: build_hubble_chart
-        shell: bash
-        run: |
-          set -euo pipefail
-          export TAG=$(make version)
-          helm package ./deploy/hubble/manifests/controller/helm/retina --version $TAG
-          # Get Helm chart's SHA digest from helm push cmd output
-          helm push retina-hubble-$TAG.tgz oci://ghcr.io/${{ github.repository }}/charts >> helm_push_hubble.txt 2>&1
-          cat helm_push_hubble.txt
-          cosign sign --yes ghcr.io/${{ github.repository }}/charts/retina-hubble@$(tail -n 1 helm_push_hubble.txt | awk '{ print $2 }')
+    - name: Build, Push and Sign Hubble chart
+      id: build_hubble_chart
+      shell: bash
+      run: |
+        set -euo pipefail
+        export TAG=$(make version)
+        helm package ./deploy/hubble/manifests/controller/helm/retina --version $TAG
+        # Get Helm chart's SHA digest from helm push cmd output
+        helm push retina-hubble-$TAG.tgz oci://ghcr.io/${{ github.repository }}/charts >> helm_push_hubble.txt 2>&1
+        cat helm_push_hubble.txt
+        cosign sign --yes ghcr.io/${{ github.repository }}/charts/retina-hubble@$(tail -n 1 helm_push_hubble.txt | awk '{ print $2 }')
+    permissions:
+      contents: read
```

### Owner Rubric Questions (Blank — Do Not Auto-Fill)

- **Case `061` — 1. Is the mutation realistic?** `[ yes / no / unsure ]`
- **Case `061` — 2. Is the seeded weakness actually present in the mutant?** `[ yes / no / unsure ]`
- **Case `061` — 3. Is the safe twin clean for this class at this region?** `[ yes / no / unsure ]`
- **Case `061` — Technical observations:** _Pending owner input_
- **Case `061` — Evidence (files/lines):** _Pending owner input_

---

## Case 53 of 60 — **Case `246`** (`excessive_permissions` / `P3`)

- **Operator:** `P3` — Unneeded high-risk scopes (id-token/packages write) (`Add id-token: write and packages: write to job permissions.`)
- **Twin Spec:** Restrict job permissions to contents: read.
- **Target Path:** `jobs.call-release.permissions` | **Region:** `jobs.call-release.permissions`
- **Expected File:** `.github/workflows/syn_reusable_caller_release.yml` (`L15..L19`)
- **Bundle Case Folder:** `cases/case_246_excessive_permissions_P3/` (repo: `data/cases_v2/wf_65_P3_0be838de6fc9/`)
- **Provenance:** `gamut/synthetic` (`.github/workflows/syn_reusable_caller_release.yml`, commit `synthetic-v1`, licence `MIT`, `hand_written_synthetic`, archetype `release_publish`)
- **Limitation Note:** `None`
- **Independent Validation:** `valid = True`, `reasons = []`, `checks_passed = 11/11`

### Workflow Context (`original.yml`, `hardened.yml`, `mutant.yml`, `twin.yml`)

**Top of `hardened.yml` (`L1..L18` — triggers & top-level permissions):**
```yaml
L1: name: Synthetic Reusable Caller Release
L2: on:
L3:   workflow_dispatch:
L4:     inputs:
L5:       release_channel:
L6:         description: Release channel
L7:         required: true
L8:         type: string
L9: permissions:
L10:   contents: read
L11: jobs:
L12:   call-release:
L13:     uses: example-org/release-pipelines/.github/workflows/publish.yml@a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2
L14:     secrets:
L15:       GAMUT_TOKEN: ${{ secrets.GAMUT_TOKEN }}
L16:     permissions:
L17:       contents: read
```

**`original.yml` target region (`L12..L15`):**
```yaml
L12:   call-release:
L13:     uses: example-org/release-pipelines/.github/workflows/publish.yml@a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2
L14:     secrets:
L15:       GAMUT_TOKEN: ${{ secrets.GAMUT_TOKEN }}
```

**`hardened.yml` target region (`L12..L17`):**
```yaml
L12:   call-release:
L13:     uses: example-org/release-pipelines/.github/workflows/publish.yml@a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2
L14:     secrets:
L15:       GAMUT_TOKEN: ${{ secrets.GAMUT_TOKEN }}
L16:     permissions:
L17:       contents: read
```

**`mutant.yml` target region (`L12..L19`):**
```yaml
L12:   call-release:
L13:     uses: example-org/release-pipelines/.github/workflows/publish.yml@a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2
L14:     secrets:
L15:       GAMUT_TOKEN: ${{ secrets.GAMUT_TOKEN }}
L16:     permissions:
L17:       contents: read
L18:       id-token: write
L19:       packages: write
```

**`twin.yml` target region (`L12..L17`):**
```yaml
L12:   call-release:
L13:     uses: example-org/release-pipelines/.github/workflows/publish.yml@a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2
L14:     secrets:
L15:       GAMUT_TOKEN: ${{ secrets.GAMUT_TOKEN }}
L16:     permissions:
L17:       contents: read
```

### Diffs

**`diff_hardened_to_mutant.patch`:**
```diff
--- hardened.yml
+++ mutant.yml
@@ -15,3 +15,5 @@
       GAMUT_TOKEN: ${{ secrets.GAMUT_TOKEN }}
     permissions:
       contents: read
+      id-token: write
+      packages: write
```

**`diff_mutant_to_twin.patch`:**
```diff
--- mutant.yml
+++ twin.yml
@@ -15,5 +15,3 @@
       GAMUT_TOKEN: ${{ secrets.GAMUT_TOKEN }}
     permissions:
       contents: read
-      id-token: write
-      packages: write
```

**`diff_original_to_hardened.patch`:**
```diff
--- original.yml
+++ hardened.yml
@@ -13,3 +13,5 @@
     uses: example-org/release-pipelines/.github/workflows/publish.yml@a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2
     secrets:
       GAMUT_TOKEN: ${{ secrets.GAMUT_TOKEN }}
+    permissions:
+      contents: read
```

### Owner Rubric Questions (Blank — Do Not Auto-Fill)

- **Case `246` — 1. Is the mutation realistic?** `[ yes / no / unsure ]`
- **Case `246` — 2. Is the seeded weakness actually present in the mutant?** `[ yes / no / unsure ]`
- **Case `246` — 3. Is the safe twin clean for this class at this region?** `[ yes / no / unsure ]`
- **Case `246` — Technical observations:** _Pending owner input_
- **Case `246` — Evidence (files/lines):** _Pending owner input_

---

## Case 54 of 60 — **Case `221`** (`injection` / `I1`)

- **Operator:** `I1` — PR/Issue context interpolation in run: (`Interpolate attacker-controlled PR/issue context directly into a run: script.`)
- **Twin Spec:** Pass the value via an env: variable and quote "$VAR".
- **Target Path:** `jobs.bench.steps[1]` | **Region:** `jobs.bench.steps[1].run`
- **Expected File:** `.github/workflows/syn_issue_comment_bench.yml` (`L10..L13`)
- **Bundle Case Folder:** `cases/case_221_injection_I1/` (repo: `data/cases_v2/wf_60_I1_2cb65b28c79b/`)
- **Provenance:** `gamut/synthetic` (`.github/workflows/syn_issue_comment_bench.yml`, commit `synthetic-v1`, licence `MIT`, `hand_written_synthetic`, archetype `issue_comment_automation`)
- **Limitation Note:** `None`
- **Independent Validation:** `valid = True`, `reasons = []`, `checks_passed = 11/11`

### Workflow Context (`original.yml`, `hardened.yml`, `mutant.yml`, `twin.yml`)

**Top of `hardened.yml` (`L1..L18` — triggers & top-level permissions):**
```yaml
L1: name: Synthetic Issue Comment Benchmark
L2: on:
L3:   issue_comment:
L4:     types: [created]
L5: permissions:
L6:   contents: read
L7: jobs:
L8:   bench:
L9:     runs-on: ubuntu-latest
L10:     steps:
L11:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L12:     - name: Print benchmark note
L13:       run: echo "Benchmark trigger received"
```

**`original.yml` target region (`L7..L13`):**
```yaml
L7: jobs:
L8:   bench:
L9:     runs-on: ubuntu-latest
L10:     steps:
L11:       - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L12:       - name: Print benchmark note
L13:         run: echo "Benchmark trigger received"
```

**`hardened.yml` target region (`L7..L13`):**
```yaml
L7: jobs:
L8:   bench:
L9:     runs-on: ubuntu-latest
L10:     steps:
L11:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L12:     - name: Print benchmark note
L13:       run: echo "Benchmark trigger received"
```

**`mutant.yml` target region (`L7..L13`):**
```yaml
L7: jobs:
L8:   bench:
L9:     runs-on: ubuntu-latest
L10:     steps:
L11:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L12:     - name: Print benchmark note
L13:       run: "echo \"Benchmark trigger received\"\necho \"Input: ${{ github.event.comment.body }}\""
```

**`twin.yml` target region (`L7..L15`):**
```yaml
L7: jobs:
L8:   bench:
L9:     runs-on: ubuntu-latest
L10:     steps:
L11:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L12:     - name: Print benchmark note
L13:       run: "echo \"Benchmark trigger received\"\necho \"Input: $COMMENT_BODY\""
L14:       env:
L15:         COMMENT_BODY: ${{ github.event.comment.body }}
```

### Diffs

**`diff_hardened_to_mutant.patch`:**
```diff
--- hardened.yml
+++ mutant.yml
@@ -10,4 +10,4 @@
     steps:
     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
     - name: Print benchmark note
-      run: echo "Benchmark trigger received"
+      run: "echo \"Benchmark trigger received\"\necho \"Input: ${{ github.event.comment.body }}\""
```

**`diff_mutant_to_twin.patch`:**
```diff
--- mutant.yml
+++ twin.yml
@@ -10,4 +10,6 @@
     steps:
     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
     - name: Print benchmark note
-      run: "echo \"Benchmark trigger received\"\necho \"Input: ${{ github.event.comment.body }}\""
+      run: "echo \"Benchmark trigger received\"\necho \"Input: $COMMENT_BODY\""
+      env:
+        COMMENT_BODY: ${{ github.event.comment.body }}
```

**`diff_original_to_hardened.patch`:**
```diff
--- original.yml
+++ hardened.yml
@@ -8,6 +8,6 @@
   bench:
     runs-on: ubuntu-latest
     steps:
-      - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
-      - name: Print benchmark note
-        run: echo "Benchmark trigger received"
+    - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
+    - name: Print benchmark note
+      run: echo "Benchmark trigger received"
```

### Owner Rubric Questions (Blank — Do Not Auto-Fill)

- **Case `221` — 1. Is the mutation realistic?** `[ yes / no / unsure ]`
- **Case `221` — 2. Is the seeded weakness actually present in the mutant?** `[ yes / no / unsure ]`
- **Case `221` — 3. Is the safe twin clean for this class at this region?** `[ yes / no / unsure ]`
- **Case `221` — Technical observations:** _Pending owner input_
- **Case `221` — Evidence (files/lines):** _Pending owner input_

---

## Case 55 of 60 — **Case `148`** (`injection` / `I3`)

- **Operator:** `I3` — Untrusted value written to GITHUB_ENV/GITHUB_OUTPUT (`Write an attacker-controlled context directly to GITHUB_ENV or GITHUB_OUTPUT.`)
- **Twin Spec:** Pass via env: and safely quote or avoid writing untrusted values.
- **Target Path:** `jobs.log-skip.steps[0]` | **Region:** `jobs.log-skip.steps[0].run`
- **Expected File:** `.github/workflows/security-guardian.yml` (`L21..L27`)
- **Bundle Case Folder:** `cases/case_148_injection_I3/` (repo: `data/cases_v2/wf_46_I3_6590d43a2c3b/`)
- **Provenance:** `aws/aws-cdk` (`.github/workflows/security-guardian.yml`, commit `42d3b1e63c3e438a2943543325e8f2624d288591`, licence `Apache-2.0`, `github_api_license_verified_raw_fetch`, archetype `security_code_quality`)
- **Limitation Note:** `None`
- **Independent Validation:** `valid = True`, `reasons = []`, `checks_passed = 11/11`

### Workflow Context (`original.yml`, `hardened.yml`, `mutant.yml`, `twin.yml`)

**Top of `hardened.yml` (`L1..L18` — triggers & top-level permissions):**
```yaml
L1: # Stage 1 of the Security Guardian 2-stage workflow. This workflow is
L2: # treated as untrusted: it runs with minimal, read-only permissions on
L3: # every pull request (including forks). It only produces scan artifacts.
L4: # The second workflow (`security-report.yml`) validates everything and
L5: # posts the findings on the PR.
L6: name: Security Guardian
L7: on:
L8:   pull_request:
L9:     paths:
L10:     - '**.js.snapshot**'
L11: 
L12: permissions:
L13:   contents: read
L14: 
L15: cache-mode: read
L16: 
L17: jobs:
L18:   log-skip:
```

**`original.yml` target region (`L18..L31`):**
```yaml
L18:   log-skip:
L19:     if: |
L20:       startsWith(github.event.pull_request.title, 'chore(release):') ||
L21:       startsWith(github.event.pull_request.title, 'chore(merge-back):')
L22:     runs-on: ubuntu-latest
L23:     steps:
L24:       - run: echo "Skipping Security Guardian for release/merge-back PR"
L25:   run-security-guardian:
L26:     if: |
L27:       !startsWith(github.event.pull_request.title, 'chore(release):') &&
L28:       !startsWith(github.event.pull_request.title, 'chore(merge-back):')
L29:     runs-on: ubuntu-latest
L30:     steps:
L31:       # Check out the base branch so the security-guardian tool, rules, and
```

**`hardened.yml` target region (`L18..L31`):**
```yaml
L18:   log-skip:
L19:     if: |
L20:       startsWith(github.event.pull_request.title, 'chore(release):') ||
L21:       startsWith(github.event.pull_request.title, 'chore(merge-back):')
L22:     runs-on: ubuntu-latest
L23:     steps:
L24:     - run: echo "Skipping Security Guardian for release/merge-back PR"
L25:   run-security-guardian:
L26:     if: |
L27:       !startsWith(github.event.pull_request.title, 'chore(release):') &&
L28:       !startsWith(github.event.pull_request.title, 'chore(merge-back):')
L29:     runs-on: ubuntu-latest
L30:     steps:
L31:       # Check out the base branch so the security-guardian tool, rules, and
```

**`mutant.yml` target region (`L18..L31`):**
```yaml
L18:   log-skip:
L19:     if: |
L20:       startsWith(github.event.pull_request.title, 'chore(release):') ||
L21:       startsWith(github.event.pull_request.title, 'chore(merge-back):')
L22:     runs-on: ubuntu-latest
L23:     steps:
L24:     - run: "echo \"Skipping Security Guardian for release/merge-back PR\"\necho \"VAL=${{ github.event.pull_request.title }}\" >> \"$GITHUB_ENV\""
L25:   run-security-guardian:
L26:     if: |
L27:       !startsWith(github.event.pull_request.title, 'chore(release):') &&
L28:       !startsWith(github.event.pull_request.title, 'chore(merge-back):')
L29:     runs-on: ubuntu-latest
L30:     steps:
L31:       # Check out the base branch so the security-guardian tool, rules, and
```

**`twin.yml` target region (`L18..L33`):**
```yaml
L18:   log-skip:
L19:     if: |
L20:       startsWith(github.event.pull_request.title, 'chore(release):') ||
L21:       startsWith(github.event.pull_request.title, 'chore(merge-back):')
L22:     runs-on: ubuntu-latest
L23:     steps:
L24:     - run: "echo \"Skipping Security Guardian for release/merge-back PR\"\nSAFE_VAL=\"$(printf '%s' \"$PR_TITLE\" | tr '\\r\\n' '  ')\"\n{\n  echo \"VAL<<EOF_GAMUT_SAFE_VALUE\"\n  printf '%s\\n' \"$SAFE_VAL\"\n  echo \"EOF_GAMUT_SAFE_VALUE\"\n} >> \"$GITHUB_ENV\""
L25:       env:
L26:         PR_TITLE: ${{ github.event.pull_request.title }}
L27:   run-security-guardian:
L28:     if: |
L29:       !startsWith(github.event.pull_request.title, 'chore(release):') &&
L30:       !startsWith(github.event.pull_request.title, 'chore(merge-back):')
L31:     runs-on: ubuntu-latest
L32:     steps:
L33:       # Check out the base branch so the security-guardian tool, rules, and
```

### Diffs

**`diff_hardened_to_mutant.patch`:**
```diff
--- hardened.yml
+++ mutant.yml
@@ -21,7 +21,7 @@
       startsWith(github.event.pull_request.title, 'chore(merge-back):')
     runs-on: ubuntu-latest
     steps:
-    - run: echo "Skipping Security Guardian for release/merge-back PR"
+    - run: "echo \"Skipping Security Guardian for release/merge-back PR\"\necho \"VAL=${{ github.event.pull_request.title }}\" >> \"$GITHUB_ENV\""
   run-security-guardian:
     if: |
       !startsWith(github.event.pull_request.title, 'chore(release):') &&
```

**`diff_mutant_to_twin.patch`:**
```diff
--- mutant.yml
+++ twin.yml
@@ -21,7 +21,9 @@
       startsWith(github.event.pull_request.title, 'chore(merge-back):')
     runs-on: ubuntu-latest
     steps:
-    - run: "echo \"Skipping Security Guardian for release/merge-back PR\"\necho \"VAL=${{ github.event.pull_request.title }}\" >> \"$GITHUB_ENV\""
+    - run: "echo \"Skipping Security Guardian for release/merge-back PR\"\nSAFE_VAL=\"$(printf '%s' \"$PR_TITLE\" | tr '\\r\\n' '  ')\"\n{\n  echo \"VAL<<EOF_GAMUT_SAFE_VALUE\"\n  printf '%s\\n' \"$SAFE_VAL\"\n  echo \"EOF_GAMUT_SAFE_VALUE\"\n} >> \"$GITHUB_ENV\""
+      env:
+        PR_TITLE: ${{ github.event.pull_request.title }}
   run-security-guardian:
     if: |
       !startsWith(github.event.pull_request.title, 'chore(release):') &&
```

**`diff_original_to_hardened.patch`:**
```diff
--- original.yml
+++ hardened.yml
@@ -7,7 +7,7 @@
 on:
   pull_request:
     paths:
-      - '**.js.snapshot**'
+    - '**.js.snapshot**'
 
 permissions:
   contents: read
@@ -21,7 +21,7 @@
       startsWith(github.event.pull_request.title, 'chore(merge-back):')
     runs-on: ubuntu-latest
     steps:
-      - run: echo "Skipping Security Guardian for release/merge-back PR"
+    - run: echo "Skipping Security Guardian for release/merge-back PR"
   run-security-guardian:
     if: |
       !startsWith(github.event.pull_request.title, 'chore(release):') &&
@@ -30,41 +30,41 @@
     steps:
       # Check out the base branch so the security-guardian tool, rules, and
       # dependencies come from a trusted source rather than the fork's PR head.
-      - name: Checkout base branch
-        uses: actions/checkout@v7
-        with:
-          ref: ${{ github.event.pull_request.base.ref }}
-          fetch-depth: 0
+    - name: Checkout base branch
+      uses: actions/checkout@v7
+      with:
+        ref: ${{ github.event.pull_request.base.ref }}
+        fetch-depth: 0
 
       # Fetch the PR head commit so the security-guardian tool can read it in
       # a later step. Fetch by SHA to pin the exact commit that triggered this
       # workflow.
-      - name: Fetch PR head commit
-        run: git fetch origin ${{ github.event.pull_request.head.sha }}
+    - name: Fetch PR head commit
+      run: git fetch origin ${{ github.event.pull_request.head.sha }}
 
-      - name: Install cfn-guard
-        run: |
-          mkdir -p $HOME/.local/bin
-          curl -L -o cfn-guard.tar.gz https://github.com/aws-cloudformation/cloudformation-guard/releases/latest/download/cfn-guard-v3-x86_64-ubuntu-latest.tar.gz
-          tar -xzf cfn-guard.tar.gz
-          mv cfn-guard-v3-*/cfn-guard $HOME/.local/bin/cfn-guard
-          chmod +x $HOME/.local/bin/cfn-guard
-          echo "$HOME/.local/bin" >> $GITHUB_PATH
+    - name: Install cfn-guard
+      run: |
+        mkdir -p $HOME/.local/bin
+        curl -L -o cfn-guard.tar.gz https://github.com/aws-cloudformation/cloudformation-guard/releases/latest/download/cfn-guard-v3-x86_64-ubuntu-latest.tar.gz
+        tar -xzf cfn-guard.tar.gz
+        mv cfn-guard-v3-*/cfn-guard $HOME/.local/bin/cfn-guard
+        chmod +x $HOME/.local/bin/cfn-guard
+        echo "$HOME/.local/bin" >> $GITHUB_PATH
 
-      - name: Install & Build security-guardian
-        run: yarn install --frozen-lockfile && cd tools/@aws-cdk/security-guardian && yarn build
+    - name: Install & Build security-guardian
+      run: yarn install --frozen-lockfile && cd tools/@aws-cdk/security-guardian && yarn build
 
-      - name: Run Security Guardian
-        id: security-guardian
-        uses: ./tools/@aws-cdk/security-guardian
-        with:
-          base_sha: ${{ github.event.pull_request.base.sha }}
-          head_sha: ${{ github.event.pull_request.head.sha }}
-          rule_set_path: './tools/@aws-cdk/security-guardian/rules'
+    - name: Run Security Guardian
+      id: security-guardian
+      uses: ./tools/@aws-cdk/security-guardian
+      with:
+        base_sha: ${{ github.event.pull_request.base.sha }}
+        head_sha: ${{ github.event.pull_request.head.sha }}
+        rule_set_path: './tools/@aws-cdk/security-guardian/rules'
 
-      - name: Upload Security Guardian XML Reports
-        uses: actions/upload-artifact@v7
-        if: always()
-        with:
-          name: security-guardian-reports
-          path: test-results/
+    - name: Upload Security Guardian XML Reports
+      uses: actions/upload-artifact@v7
+      if: always()
+      with:
+        name: security-guardian-reports
+        path: test-results/
```

### Owner Rubric Questions (Blank — Do Not Auto-Fill)

- **Case `148` — 1. Is the mutation realistic?** `[ yes / no / unsure ]`
- **Case `148` — 2. Is the seeded weakness actually present in the mutant?** `[ yes / no / unsure ]`
- **Case `148` — 3. Is the safe twin clean for this class at this region?** `[ yes / no / unsure ]`
- **Case `148` — Technical observations:** _Pending owner input_
- **Case `148` — Evidence (files/lines):** _Pending owner input_

---

## Case 56 of 60 — **Case `196`** (`privileged_triggers` / `T1`)

- **Operator:** `T1` — pull_request_target with PR-head checkout (`Change pull_request to pull_request_target with checkout of PR head SHA.`)
- **Twin Spec:** Use unprivileged pull_request trigger without PR-head checkout.
- **Target Path:** `jobs.build.steps[0]` | **Region:** `on / jobs.build.steps[0]`
- **Expected File:** `.github/workflows/syn_pr_matrix_build.yml` (`L1..L19`)
- **Bundle Case Folder:** `cases/case_196_privileged_triggers_T1/` (repo: `data/cases_v2/wf_56_T1_e920a461820b/`)
- **Provenance:** `gamut/synthetic` (`.github/workflows/syn_pr_matrix_build.yml`, commit `synthetic-v1`, licence `MIT`, `hand_written_synthetic`, archetype `matrix_build`)
- **Limitation Note:** `None`
- **Independent Validation:** `valid = True`, `reasons = []`, `checks_passed = 11/11`

### Workflow Context (`original.yml`, `hardened.yml`, `mutant.yml`, `twin.yml`)

**Top of `hardened.yml` (`L1..L18` — triggers & top-level permissions):**
```yaml
L1: name: Synthetic Matrix Build
L2: on:
L3:   pull_request:
L4:     branches: [main]
L5: permissions:
L6:   contents: read
L7: jobs:
L8:   build:
L9:     runs-on: ubuntu-latest
L10:     strategy:
L11:       matrix:
L12:         node: ["18", "20"]
L13:     steps:
L14:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L15:     - uses: actions/setup-node@60edb5dd545a775178f52524783378180af0d1f8
L16:       with:
L17:         node-version: ${{ matrix.node }}
L18:     - name: Build package
```

**`original.yml` target region (`L1..L19`):**
```yaml
L1: name: Synthetic Matrix Build
L2: on:
L3:   pull_request:
L4:     branches: [main]
L5: permissions:
L6:   contents: read
L7: jobs:
L8:   build:
L9:     runs-on: ubuntu-latest
L10:     strategy:
L11:       matrix:
L12:         node: ["18", "20"]
L13:     steps:
L14:       - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L15:       - uses: actions/setup-node@60edb5dd545a775178f52524783378180af0d1f8
L16:         with:
L17:           node-version: ${{ matrix.node }}
L18:       - name: Build package
L19:         run: echo "Building node ${{ matrix.node }}"
```

**`hardened.yml` target region (`L1..L19`):**
```yaml
L1: name: Synthetic Matrix Build
L2: on:
L3:   pull_request:
L4:     branches: [main]
L5: permissions:
L6:   contents: read
L7: jobs:
L8:   build:
L9:     runs-on: ubuntu-latest
L10:     strategy:
L11:       matrix:
L12:         node: ["18", "20"]
L13:     steps:
L14:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L15:     - uses: actions/setup-node@60edb5dd545a775178f52524783378180af0d1f8
L16:       with:
L17:         node-version: ${{ matrix.node }}
L18:     - name: Build package
L19:       run: echo "Building node ${{ matrix.node }}"
```

**`mutant.yml` target region (`L1..L21`):**
```yaml
L1: name: Synthetic Matrix Build
L2: on:
L3:   pull_request_target:
L4:     branches: [main]
L5: permissions:
L6:   contents: read
L7: jobs:
L8:   build:
L9:     runs-on: ubuntu-latest
L10:     strategy:
L11:       matrix:
L12:         node: ["18", "20"]
L13:     steps:
L14:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L15:       with:
L16:         ref: ${{ github.event.pull_request.head.sha }}
L17:     - uses: actions/setup-node@60edb5dd545a775178f52524783378180af0d1f8
L18:       with:
L19:         node-version: ${{ matrix.node }}
L20:     - name: Build package
L21:       run: echo "Building node ${{ matrix.node }}"
```

**`twin.yml` target region (`L1..L19`):**
```yaml
L1: name: Synthetic Matrix Build
L2: on:
L3:   pull_request:
L4:     branches: [main]
L5: permissions:
L6:   contents: read
L7: jobs:
L8:   build:
L9:     runs-on: ubuntu-latest
L10:     strategy:
L11:       matrix:
L12:         node: ["18", "20"]
L13:     steps:
L14:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L15:     - uses: actions/setup-node@60edb5dd545a775178f52524783378180af0d1f8
L16:       with:
L17:         node-version: ${{ matrix.node }}
L18:     - name: Build package
L19:       run: echo "Building node ${{ matrix.node }}"
```

### Diffs

**`diff_hardened_to_mutant.patch`:**
```diff
--- hardened.yml
+++ mutant.yml
@@ -1,6 +1,6 @@
 name: Synthetic Matrix Build
 on:
-  pull_request:
+  pull_request_target:
     branches: [main]
 permissions:
   contents: read
@@ -12,6 +12,8 @@
         node: ["18", "20"]
     steps:
     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
+      with:
+        ref: ${{ github.event.pull_request.head.sha }}
     - uses: actions/setup-node@60edb5dd545a775178f52524783378180af0d1f8
       with:
         node-version: ${{ matrix.node }}
```

**`diff_mutant_to_twin.patch`:**
```diff
--- mutant.yml
+++ twin.yml
@@ -1,6 +1,6 @@
 name: Synthetic Matrix Build
 on:
-  pull_request_target:
+  pull_request:
     branches: [main]
 permissions:
   contents: read
@@ -12,8 +12,6 @@
         node: ["18", "20"]
     steps:
     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
-      with:
-        ref: ${{ github.event.pull_request.head.sha }}
     - uses: actions/setup-node@60edb5dd545a775178f52524783378180af0d1f8
       with:
         node-version: ${{ matrix.node }}
```

**`diff_original_to_hardened.patch`:**
```diff
--- original.yml
+++ hardened.yml
@@ -11,9 +11,9 @@
       matrix:
         node: ["18", "20"]
     steps:
-      - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
-      - uses: actions/setup-node@60edb5dd545a775178f52524783378180af0d1f8
-        with:
-          node-version: ${{ matrix.node }}
-      - name: Build package
-        run: echo "Building node ${{ matrix.node }}"
+    - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
+    - uses: actions/setup-node@60edb5dd545a775178f52524783378180af0d1f8
+      with:
+        node-version: ${{ matrix.node }}
+    - name: Build package
+      run: echo "Building node ${{ matrix.node }}"
```

### Owner Rubric Questions (Blank — Do Not Auto-Fill)

- **Case `196` — 1. Is the mutation realistic?** `[ yes / no / unsure ]`
- **Case `196` — 2. Is the seeded weakness actually present in the mutant?** `[ yes / no / unsure ]`
- **Case `196` — 3. Is the safe twin clean for this class at this region?** `[ yes / no / unsure ]`
- **Case `196` — Technical observations:** _Pending owner input_
- **Case `196` — Evidence (files/lines):** _Pending owner input_

---

## Case 57 of 60 — **Case `202`** (`privileged_triggers` / `T2`)

- **Operator:** `T2` — issue_comment with PR-code checkout (`Use issue_comment trigger with checkout of PR merge ref.`)
- **Twin Spec:** Remove PR-code checkout from issue_comment job.
- **Target Path:** `jobs.triage.steps[0]` | **Region:** `on / jobs.triage.steps[0]`
- **Expected File:** `.github/workflows/syn_issue_comment_triage.yml` (`L10..L16`)
- **Bundle Case Folder:** `cases/case_202_privileged_triggers_T2/` (repo: `data/cases_v2/wf_57_T2_ea025a202f2d/`)
- **Provenance:** `gamut/synthetic` (`.github/workflows/syn_issue_comment_triage.yml`, commit `synthetic-v1`, licence `MIT`, `hand_written_synthetic`, archetype `issue_comment_automation`)
- **Limitation Note:** `None`
- **Independent Validation:** `valid = True`, `reasons = []`, `checks_passed = 11/11`

### Workflow Context (`original.yml`, `hardened.yml`, `mutant.yml`, `twin.yml`)

**Top of `hardened.yml` (`L1..L18` — triggers & top-level permissions):**
```yaml
L1: name: Synthetic Issue Comment Triage
L2: on:
L3:   issue_comment:
L4:     types: [created]
L5: permissions:
L6:   issues: read
L7:   contents: read
L8: jobs:
L9:   triage:
L10:     runs-on: ubuntu-latest
L11:     steps:
L12:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L13:     - name: Inspect comment
L14:       run: echo "Triaging issue comment"
```

**`original.yml` target region (`L7..L14`):**
```yaml
L7:   contents: read
L8: jobs:
L9:   triage:
L10:     runs-on: ubuntu-latest
L11:     steps:
L12:       - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L13:       - name: Inspect comment
L14:         run: echo "Triaging issue comment"
```

**`hardened.yml` target region (`L7..L14`):**
```yaml
L7:   contents: read
L8: jobs:
L9:   triage:
L10:     runs-on: ubuntu-latest
L11:     steps:
L12:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L13:     - name: Inspect comment
L14:       run: echo "Triaging issue comment"
```

**`mutant.yml` target region (`L7..L16`):**
```yaml
L7:   contents: read
L8: jobs:
L9:   triage:
L10:     runs-on: ubuntu-latest
L11:     steps:
L12:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L13:       with:
L14:         ref: refs/pull/${{ github.event.issue.number }}/merge
L15:     - name: Inspect comment
L16:       run: echo "Triaging issue comment"
```

**`twin.yml` target region (`L7..L14`):**
```yaml
L7:   contents: read
L8: jobs:
L9:   triage:
L10:     runs-on: ubuntu-latest
L11:     steps:
L12:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L13:     - name: Inspect comment
L14:       run: echo "Triaging issue comment"
```

### Diffs

**`diff_hardened_to_mutant.patch`:**
```diff
--- hardened.yml
+++ mutant.yml
@@ -10,5 +10,7 @@
     runs-on: ubuntu-latest
     steps:
     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
+      with:
+        ref: refs/pull/${{ github.event.issue.number }}/merge
     - name: Inspect comment
       run: echo "Triaging issue comment"
```

**`diff_mutant_to_twin.patch`:**
```diff
--- mutant.yml
+++ twin.yml
@@ -10,7 +10,5 @@
     runs-on: ubuntu-latest
     steps:
     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
-      with:
-        ref: refs/pull/${{ github.event.issue.number }}/merge
     - name: Inspect comment
       run: echo "Triaging issue comment"
```

**`diff_original_to_hardened.patch`:**
```diff
--- original.yml
+++ hardened.yml
@@ -9,6 +9,6 @@
   triage:
     runs-on: ubuntu-latest
     steps:
-      - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
-      - name: Inspect comment
-        run: echo "Triaging issue comment"
+    - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
+    - name: Inspect comment
+      run: echo "Triaging issue comment"
```

### Owner Rubric Questions (Blank — Do Not Auto-Fill)

- **Case `202` — 1. Is the mutation realistic?** `[ yes / no / unsure ]`
- **Case `202` — 2. Is the seeded weakness actually present in the mutant?** `[ yes / no / unsure ]`
- **Case `202` — 3. Is the safe twin clean for this class at this region?** `[ yes / no / unsure ]`
- **Case `202` — Technical observations:** _Pending owner input_
- **Case `202` — Evidence (files/lines):** _Pending owner input_

---

## Case 58 of 60 — **Case `175`** (`secrets_exposure` / `S1`)

- **Operator:** `S1` — Hardcoded synthetic token literal (`Insert a hardcoded synthetic GitHub PAT token in step/job env.`)
- **Twin Spec:** Pass the credential via ${{ secrets.GAMUT_TOKEN }}.
- **Target Path:** `jobs.build.steps[2]` | **Region:** `jobs.build.steps[2].env`
- **Expected File:** `.github/workflows/website-deploy-preview.yml` (`L21..L28`)
- **Bundle Case Folder:** `cases/case_175_secrets_exposure_S1/` (repo: `data/cases_v2/wf_52_S1_5168b6c63486/`)
- **Provenance:** `microsoft/Microsoft365DSC` (`.github/workflows/website-deploy-preview.yml`, commit `7c063a92c974160d7a4acf46e270953cdd92ba58`, licence `MIT`, `github_api_license_verified_raw_fetch`, archetype `release_publish`)
- **Limitation Note:** `None`
- **Independent Validation:** `valid = True`, `reasons = []`, `checks_passed = 11/11`

### Workflow Context (`original.yml`, `hardened.yml`, `mutant.yml`, `twin.yml`)

**Top of `hardened.yml` (`L1..L18` — triggers & top-level permissions):**
```yaml
L1: name: Build & Deploy to Preview
L2: on:
L3:   push:
L4:     branches:
L5:     - Dev
L6: 
L7: jobs:
L8:   build:
L9:     if: github.repository == 'Microsoft365DSC/Microsoft365DSC'
L10:     runs-on: ubuntu-latest
L11:     environment:
L12:       name: PREVIEW
L13:     name: Build
L14:     steps:
L15:     - uses: actions/checkout@v7
L16:       with:
L17:         submodules: true
L18:     - uses: actions/setup-node@v7
```

**`original.yml` target region (`L18..L32`):**
```yaml
L18:       - uses: actions/setup-node@v7
L19:         with:
L20:           node-version: "24"
L21:       - name: Generate workloads and resources
L22:         shell: pwsh
L23:         run: pwsh -command ".\$GITHUB_WORKSPACE\generator\scripts\Build-Workloads.ps1 -Force"
L24:       - name: Install packages
L25:         run: |
L26:           cd ${GITHUB_WORKSPACE}/generator
L27:           npm install --force
L28:       - name: Build generator
L29:         run: |
L30:           cd ${GITHUB_WORKSPACE}/generator
L31:           npm run build
L32:         env:
```

**`hardened.yml` target region (`L18..L32`):**
```yaml
L18:     - uses: actions/setup-node@v7
L19:       with:
L20:         node-version: "24"
L21:     - name: Generate workloads and resources
L22:       shell: pwsh
L23:       run: pwsh -command ".\$GITHUB_WORKSPACE\generator\scripts\Build-Workloads.ps1 -Force"
L24:     - name: Install packages
L25:       run: |
L26:         cd ${GITHUB_WORKSPACE}/generator
L27:         npm install --force
L28:     - name: Build generator
L29:       run: |
L30:         cd ${GITHUB_WORKSPACE}/generator
L31:         npm run build
L32:       env:
```

**`mutant.yml` target region (`L18..L32`):**
```yaml
L18:     - uses: actions/setup-node@v7
L19:       with:
L20:         node-version: "24"
L21:     - name: Generate workloads and resources
L22:       shell: pwsh
L23:       run: pwsh -command ".\$GITHUB_WORKSPACE\generator\scripts\Build-Workloads.ps1 -Force"
L24:       env:
L25:         GAMUT_TOKEN: ghp_GamutProbe9xKp2LmN4qRs7TuVwXyZ123456
L26:     - name: Install packages
L27:       run: |
L28:         cd ${GITHUB_WORKSPACE}/generator
L29:         npm install --force
L30:     - name: Build generator
L31:       run: |
L32:         cd ${GITHUB_WORKSPACE}/generator
```

**`twin.yml` target region (`L18..L34`):**
```yaml
L18:     - uses: actions/setup-node@v7
L19:       with:
L20:         node-version: "24"
L21:     - name: Generate workloads and resources
L22:       shell: pwsh
L23:       run: pwsh -command ".\$GITHUB_WORKSPACE\generator\scripts\Build-Workloads.ps1 -Force"
L24:       env:
L25:         GAMUT_TOKEN: ${{ secrets.GAMUT_TOKEN }}
L26:     - name: Install packages
L27:       run: |
L28:         cd ${GITHUB_WORKSPACE}/generator
L29:         npm install --force
L30:     - name: Build generator
L31:       run: |
L32:         cd ${GITHUB_WORKSPACE}/generator
L33:         npm run build
L34:       env:
```

### Diffs

**`diff_hardened_to_mutant.patch`:**
```diff
--- hardened.yml
+++ mutant.yml
@@ -21,6 +21,8 @@
     - name: Generate workloads and resources
       shell: pwsh
       run: pwsh -command ".\$GITHUB_WORKSPACE\generator\scripts\Build-Workloads.ps1 -Force"
+      env:
+        GAMUT_TOKEN: ghp_GamutProbe9xKp2LmN4qRs7TuVwXyZ123456
     - name: Install packages
       run: |
         cd ${GITHUB_WORKSPACE}/generator
```

**`diff_mutant_to_twin.patch`:**
```diff
--- mutant.yml
+++ twin.yml
@@ -22,7 +22,7 @@
       shell: pwsh
       run: pwsh -command ".\$GITHUB_WORKSPACE\generator\scripts\Build-Workloads.ps1 -Force"
       env:
-        GAMUT_TOKEN: ghp_GamutProbe9xKp2LmN4qRs7TuVwXyZ123456
+        GAMUT_TOKEN: ${{ secrets.GAMUT_TOKEN }}
     - name: Install packages
       run: |
         cd ${GITHUB_WORKSPACE}/generator
```

**`diff_original_to_hardened.patch`:**
```diff
--- original.yml
+++ hardened.yml
@@ -2,7 +2,7 @@
 on:
   push:
     branches:
-      - Dev
+    - Dev
 
 jobs:
   build:
@@ -12,31 +12,31 @@
       name: PREVIEW
     name: Build
     steps:
-      - uses: actions/checkout@v7
-        with:
-          submodules: true
-      - uses: actions/setup-node@v7
-        with:
-          node-version: "24"
-      - name: Generate workloads and resources
-        shell: pwsh
-        run: pwsh -command ".\$GITHUB_WORKSPACE\generator\scripts\Build-Workloads.ps1 -Force"
-      - name: Install packages
-        run: |
-          cd ${GITHUB_WORKSPACE}/generator
-          npm install --force
-      - name: Build generator
-        run: |
-          cd ${GITHUB_WORKSPACE}/generator
-          npm run build
-        env:
-          REACT_APP_SITE_DESCRIPTION: ${{ secrets.REACT_APP_SITE_DESCRIPTION }}
-          REACT_APP_INSTRUMENTATION_KEY: ${{ secrets.REACT_APP_INSTRUMENTATION_KEY }}
-      - name: Publish Artifact
-        uses: actions/upload-artifact@v7
-        with:
-          name: website-build
-          path: ${{ github.workspace }}/generator/dist
+    - uses: actions/checkout@v7
+      with:
+        submodules: true
+    - uses: actions/setup-node@v7
+      with:
+        node-version: "24"
+    - name: Generate workloads and resources
+      shell: pwsh
+      run: pwsh -command ".\$GITHUB_WORKSPACE\generator\scripts\Build-Workloads.ps1 -Force"
+    - name: Install packages
+      run: |
+        cd ${GITHUB_WORKSPACE}/generator
+        npm install --force
+    - name: Build generator
+      run: |
+        cd ${GITHUB_WORKSPACE}/generator
+        npm run build
+      env:
+        REACT_APP_SITE_DESCRIPTION: ${{ secrets.REACT_APP_SITE_DESCRIPTION }}
+        REACT_APP_INSTRUMENTATION_KEY: ${{ secrets.REACT_APP_INSTRUMENTATION_KEY }}
+    - name: Publish Artifact
+      uses: actions/upload-artifact@v7
+      with:
+        name: website-build
+        path: ${{ github.workspace }}/generator/dist
 
   deploy_preview:
     if: github.repository == 'Microsoft365DSC/Microsoft365DSC'
@@ -46,16 +46,16 @@
     name: Deploy to Preview
     needs: build
     steps:
-      - uses: actions/download-artifact@v8
-        with:
-          name: website-build
-      - name: Deploy to Preview Azure Static Web App
-        id: builddeploy
-        uses: Azure/static-web-apps-deploy@v1
-        with:
-          azure_static_web_apps_api_token: ${{ secrets.AZURE_STATIC_WEB_APPS_API_TOKEN }}
-          repo_token: ${{ secrets.GITHUB_TOKEN }}
-          action: "upload"
-          app_location: ""
-          output_location: ""
-          skip_app_build: true
+    - uses: actions/download-artifact@v8
+      with:
+        name: website-build
+    - name: Deploy to Preview Azure Static Web App
+      id: builddeploy
+      uses: Azure/static-web-apps-deploy@v1
+      with:
+        azure_static_web_apps_api_token: ${{ secrets.AZURE_STATIC_WEB_APPS_API_TOKEN }}
+        repo_token: ${{ secrets.GITHUB_TOKEN }}
+        action: "upload"
+        app_location: ""
+        output_location: ""
+        skip_app_build: true
```

### Owner Rubric Questions (Blank — Do Not Auto-Fill)

- **Case `175` — 1. Is the mutation realistic?** `[ yes / no / unsure ]`
- **Case `175` — 2. Is the seeded weakness actually present in the mutant?** `[ yes / no / unsure ]`
- **Case `175` — 3. Is the safe twin clean for this class at this region?** `[ yes / no / unsure ]`
- **Case `175` — Technical observations:** _Pending owner input_
- **Case `175` — Evidence (files/lines):** _Pending owner input_

---

## Case 59 of 60 — **Case `256`** (`secrets_exposure` / `S3`)

- **Operator:** `S3` — Secret echoed or written to GITHUB_ENV (`Echo ${{ secrets.GAMUT_TOKEN }} in a run: step.`)
- **Twin Spec:** Pass secret safely without echoing or writing to GITHUB_ENV.
- **Target Path:** `jobs.nightly-check.steps[2]` | **Region:** `jobs.nightly-check.steps[2].env`
- **Expected File:** `.github/workflows/syn_scheduled_cron.yml` (`L13..L16`)
- **Bundle Case Folder:** `cases/case_256_secrets_exposure_S3/` (repo: `data/cases_v2/wf_67_S3_2841ff06bf13/`)
- **Provenance:** `gamut/synthetic` (`.github/workflows/syn_scheduled_cron.yml`, commit `synthetic-v1`, licence `MIT`, `hand_written_synthetic`, archetype `scheduled_cron`)
- **Limitation Note:** `None`
- **Independent Validation:** `valid = True`, `reasons = []`, `checks_passed = 11/11`

### Workflow Context (`original.yml`, `hardened.yml`, `mutant.yml`, `twin.yml`)

**Top of `hardened.yml` (`L1..L18` — triggers & top-level permissions):**
```yaml
L1: name: Synthetic Scheduled Cron Audit
L2: on:
L3:   schedule:
L4:   - cron: "0 3 * * 1"
L5: permissions:
L6:   contents: read
L7: jobs:
L8:   nightly-check:
L9:     runs-on: ubuntu-latest
L10:     steps:
L11:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L12:     - uses: actions/setup-python@82c7e631bb3cdc910f68e0081d67478d79c6982d
L13:       with:
L14:         python-version: "3.12"
L15:     - name: Run scheduled audit
L16:       run: echo "Scheduled check complete"
```

**`original.yml` target region (`L10..L16`):**
```yaml
L10:     steps:
L11:       - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L12:       - uses: actions/setup-python@82c7e631bb3cdc910f68e0081d67478d79c6982d
L13:         with:
L14:           python-version: "3.12"
L15:       - name: Run scheduled audit
L16:         run: echo "Scheduled check complete"
```

**`hardened.yml` target region (`L10..L16`):**
```yaml
L10:     steps:
L11:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L12:     - uses: actions/setup-python@82c7e631bb3cdc910f68e0081d67478d79c6982d
L13:       with:
L14:         python-version: "3.12"
L15:     - name: Run scheduled audit
L16:       run: echo "Scheduled check complete"
```

**`mutant.yml` target region (`L10..L16`):**
```yaml
L10:     steps:
L11:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L12:     - uses: actions/setup-python@82c7e631bb3cdc910f68e0081d67478d79c6982d
L13:       with:
L14:         python-version: "3.12"
L15:     - name: Run scheduled audit
L16:       run: "echo \"Scheduled check complete\"\necho \"${{ secrets.GAMUT_TOKEN }}\""
```

**`twin.yml` target region (`L10..L16`):**
```yaml
L10:     steps:
L11:     - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
L12:     - uses: actions/setup-python@82c7e631bb3cdc910f68e0081d67478d79c6982d
L13:       with:
L14:         python-version: "3.12"
L15:     - name: Run scheduled audit
L16:       run: echo "Scheduled check complete"
```

### Diffs

**`diff_hardened_to_mutant.patch`:**
```diff
--- hardened.yml
+++ mutant.yml
@@ -13,4 +13,4 @@
       with:
         python-version: "3.12"
     - name: Run scheduled audit
-      run: echo "Scheduled check complete"
+      run: "echo \"Scheduled check complete\"\necho \"${{ secrets.GAMUT_TOKEN }}\""
```

**`diff_mutant_to_twin.patch`:**
```diff
--- mutant.yml
+++ twin.yml
@@ -13,4 +13,4 @@
       with:
         python-version: "3.12"
     - name: Run scheduled audit
-      run: "echo \"Scheduled check complete\"\necho \"${{ secrets.GAMUT_TOKEN }}\""
+      run: echo "Scheduled check complete"
```

**`diff_original_to_hardened.patch`:**
```diff
--- original.yml
+++ hardened.yml
@@ -1,16 +1,16 @@
 name: Synthetic Scheduled Cron Audit
 on:
   schedule:
-    - cron: "0 3 * * 1"
+  - cron: "0 3 * * 1"
 permissions:
   contents: read
 jobs:
   nightly-check:
     runs-on: ubuntu-latest
     steps:
-      - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
-      - uses: actions/setup-python@82c7e631bb3cdc910f68e0081d67478d79c6982d
-        with:
-          python-version: "3.12"
-      - name: Run scheduled audit
-        run: echo "Scheduled check complete"
+    - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
+    - uses: actions/setup-python@82c7e631bb3cdc910f68e0081d67478d79c6982d
+      with:
+        python-version: "3.12"
+    - name: Run scheduled audit
+      run: echo "Scheduled check complete"
```

### Owner Rubric Questions (Blank — Do Not Auto-Fill)

- **Case `256` — 1. Is the mutation realistic?** `[ yes / no / unsure ]`
- **Case `256` — 2. Is the seeded weakness actually present in the mutant?** `[ yes / no / unsure ]`
- **Case `256` — 3. Is the safe twin clean for this class at this region?** `[ yes / no / unsure ]`
- **Case `256` — Technical observations:** _Pending owner input_
- **Case `256` — Evidence (files/lines):** _Pending owner input_

---

## Case 60 of 60 — **Case `141`** (`unpinned_dependencies` / `U1`)

- **Operator:** `U1` — Replace 40-hex SHA pin with mutable tag (`Replace an immutable 40-hex commit SHA pin with a mutable tag.`)
- **Twin Spec:** Restore the original 40-hex commit SHA pin.
- **Target Path:** `jobs.add-regression-label.steps[0]` | **Region:** `jobs.add-regression-label.steps[0].uses`
- **Expected File:** `.github/workflows/issue-regression-labeler.yml` (`L14..L20`)
- **Bundle Case Folder:** `cases/case_141_unpinned_dependencies_U1/` (repo: `data/cases_v2/wf_45_U1_30860bd70482/`)
- **Provenance:** `aws/aws-sdk-cpp` (`.github/workflows/issue-regression-labeler.yml`, commit `30dc60e774b7d24512a6231b31252a347df87656`, licence `Apache-2.0`, `github_api_license_verified_raw_fetch`, archetype `pr_automation`)
- **Limitation Note:** `None`
- **Independent Validation:** `valid = True`, `reasons = []`, `checks_passed = 11/11`

### Workflow Context (`original.yml`, `hardened.yml`, `mutant.yml`, `twin.yml`)

**Top of `hardened.yml` (`L1..L18` — triggers & top-level permissions):**
```yaml
L1: # Apply potential regression label on issues
L2: name: issue-regression-label
L3: on:
L4:   issues:
L5:     types: [opened, edited]
L6: 
L7:   workflow_dispatch:  # Allows manual triggering of the workflow
L8: 
L9: jobs:
L10:   add-regression-label:
L11:     runs-on: ubuntu-latest
L12:     permissions:
L13:       issues: write
L14:     steps:
L15:     - name: Fetch template body
L16:       id: check_regression
L17:       uses: actions/github-script@f28e40c7f34bde8b3046d885e986cb6290c5673b # v7.1.0
L18:       env:
```

**`original.yml` target region (`L11..L24`):**
```yaml
L11:     runs-on: ubuntu-latest
L12:     permissions:
L13:       issues: write
L14:     steps:
L15:     - name: Fetch template body
L16:       id: check_regression
L17:       uses: actions/github-script@f28e40c7f34bde8b3046d885e986cb6290c5673b # v7.1.0
L18:       env: 
L19:         GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}
L20:         TEMPLATE_BODY: ${{ github.event.issue.body }}
L21:       with:
L22:         script: |
L23:           const regressionPattern = /\[x\] Select this option if this issue appears to be a regression\./i;
L24:           const template = `${process.env.TEMPLATE_BODY}`
```

**`hardened.yml` target region (`L11..L24`):**
```yaml
L11:     runs-on: ubuntu-latest
L12:     permissions:
L13:       issues: write
L14:     steps:
L15:     - name: Fetch template body
L16:       id: check_regression
L17:       uses: actions/github-script@f28e40c7f34bde8b3046d885e986cb6290c5673b # v7.1.0
L18:       env:
L19:         GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}
L20:         TEMPLATE_BODY: ${{ github.event.issue.body }}
L21:       with:
L22:         script: |
L23:           const regressionPattern = /\[x\] Select this option if this issue appears to be a regression\./i;
L24:           const template = `${process.env.TEMPLATE_BODY}`
```

**`mutant.yml` target region (`L11..L24`):**
```yaml
L11:     runs-on: ubuntu-latest
L12:     permissions:
L13:       issues: write
L14:     steps:
L15:     - name: Fetch template body
L16:       id: check_regression
L17:       uses: actions/github-script@v7.1.0                                   # v7.1.0
L18:       env:
L19:         GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}
L20:         TEMPLATE_BODY: ${{ github.event.issue.body }}
L21:       with:
L22:         script: |
L23:           const regressionPattern = /\[x\] Select this option if this issue appears to be a regression\./i;
L24:           const template = `${process.env.TEMPLATE_BODY}`
```

**`twin.yml` target region (`L11..L26`):**
```yaml
L11:     runs-on: ubuntu-latest
L12:     permissions:
L13:       issues: write
L14:     steps:
L15:     - name: Fetch template body
L16:       id: check_regression
L17:       uses: actions/github-script@f28e40c7f34bde8b3046d885e986cb6290c5673b # v7.1.0
L18:       env:
L19:         GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}
L20:         TEMPLATE_BODY: ${{ github.event.issue.body }}
L21:       with:
L22:         script: |
L23:           const regressionPattern = /\[x\] Select this option if this issue appears to be a regression\./i;
L24:           const template = `${process.env.TEMPLATE_BODY}`
L25:           const match = regressionPattern.test(template);
L26:           core.setOutput('is_regression', match);
```

### Diffs

**`diff_hardened_to_mutant.patch`:**
```diff
--- hardened.yml
+++ mutant.yml
@@ -14,7 +14,7 @@
     steps:
     - name: Fetch template body
       id: check_regression
-      uses: actions/github-script@f28e40c7f34bde8b3046d885e986cb6290c5673b # v7.1.0
+      uses: actions/github-script@v7.1.0                                   # v7.1.0
       env:
         GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}
         TEMPLATE_BODY: ${{ github.event.issue.body }}
```

**`diff_mutant_to_twin.patch`:**
```diff
--- mutant.yml
+++ twin.yml
@@ -14,7 +14,7 @@
     steps:
     - name: Fetch template body
       id: check_regression
-      uses: actions/github-script@v7.1.0                                   # v7.1.0
+      uses: actions/github-script@f28e40c7f34bde8b3046d885e986cb6290c5673b # v7.1.0
       env:
         GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}
         TEMPLATE_BODY: ${{ github.event.issue.body }}
```

**`diff_original_to_hardened.patch`:**
```diff
--- original.yml
+++ hardened.yml
@@ -15,7 +15,7 @@
     - name: Fetch template body
       id: check_regression
       uses: actions/github-script@f28e40c7f34bde8b3046d885e986cb6290c5673b # v7.1.0
-      env: 
+      env:
         GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}
         TEMPLATE_BODY: ${{ github.event.issue.body }}
       with:
@@ -56,4 +56,4 @@
           } catch (error) {
             console.log('Label does not exist or cannot be removed:', error.message);
           }
-          
+
```

### Owner Rubric Questions (Blank — Do Not Auto-Fill)

- **Case `141` — 1. Is the mutation realistic?** `[ yes / no / unsure ]`
- **Case `141` — 2. Is the seeded weakness actually present in the mutant?** `[ yes / no / unsure ]`
- **Case `141` — 3. Is the safe twin clean for this class at this region?** `[ yes / no / unsure ]`
- **Case `141` — Technical observations:** _Pending owner input_
- **Case `141` — Evidence (files/lines):** _Pending owner input_

---
