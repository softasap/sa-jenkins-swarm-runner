sa-jenkins-swarm-runner
=======================

[![Build Status](https://github.com/softasap/sa-jenkins-swarm-runner/workflows/CI/badge.svg?event=push)](https://github.com/softasap/sa-jenkins-swarm-runner/actions?query=workflow%3ACI)


Basic role for jenkins runners based on swarm client plugin

The role installs java (distro-tracked OpenJDK 21 — the current swarm client
requires Java 17+), downloads the pinned swarm-client jar from the Jenkins
maven repository (verifying the published `.sha256` sidecar), and wires it as
a service that joins your Jenkins master. Systemd, OpenRC (Alpine) and the
legacy upstart init paths are covered.

Example of usage:

Simple

```YAML

     - {
         role: "sa-jenkins-swarm-runner",
         option_install_java: true,
         cd_address: https://cd.your.address,
         # specify user on your mothership jenkins
         cd_user: "{{ cd_env }}-builder",
         # specify user password on your mothership jenkins
         cd_pwd: ""

       }


```

Advanced

```YAML

     - {
         role: "sa-jenkins-swarm-runner",
         option_install_java: true,
         cd_address: https://cd.your.address,
         # specify user on your mothership jenkins
         cd_user: "{{ cd_env }}-builder",
         # specify user password on your mothership jenkins
         cd_pwd: "",
         agent_version: "1258.vda_14ddda_0613",
         agent_extra_params: "-disableClientsUniqueId -mode exclusive",
         cd_slave_executors: 1,
         agent_user: jenkins,
         agent_install_dir: /opt/jenkins,



       }


```

Role variables
--------------

| Variable | Default | Notes |
|---|---|---|
| `option_install_java` | `true` | install a distro-tracked OpenJDK before the agent |
| `java_version` | `21` | semantic knob; resolves via the per-family map (see below) |
| `agent_version` | `1258.vda_14ddda_0613` | swarm client release pin (3.x line ended at 3.51; project moved to Jenkins-core-style versions) |
| `agent_download_base` | `https://repo.jenkins-ci.org/releases/org/jenkins-ci/plugins/swarm-client` | artifact endpoint; jar + `.sha256` sidecar both fetched |
| `agent_extra_params` | `-disableClientsUniqueId -deleteExistingClients -webSocket -mode exclusive` | passed verbatim to the client (`-deleteExistingClients` makes restart-safe rejoin work; `-webSocket` carries remoting over the HTTP port when the master's inbound TCP agent port is disabled) |
| `cd_address` | `https://cd.your.address` | your Jenkins master URL |
| `cd_user` / `cd_pwd` | `swarm-builder` / empty | credentials the client joins with (api token or password); the rendered unit is root-only (`0600`) and the templating tasks are `no_log` |
| `cd_slave_executors` | `1` | executors registered on the master |
| `cd_env` | `swarm` | default label for the agent |
| `agent_user` | `jenkins` | system user running the client |
| `agent_install_dir` | `/opt/jenkins` | install root and agent fsroot |
| `agent_groups` | undefined | optional extra groups for `agent_user` |

Java per family (distro-tracked, sa-bamboo/sa-box-jenkins pattern):
Debian `openjdk-21-jdk` (major-version override layer exists in
`vars/main.yml` for future distros), EL `java-21-openjdk-devel`, Alpine
`openjdk21-jre` explicitly — the generic/alpine319 box pins stale v3.18 apk
repos while running 3.19.0 userland (the role realigns the mirrors with the
installed release first, a no-op on honest boxes); the virtual `java-jre`
resolves to openjdk17 there, which is below the floor the current master's
remoting agent classes impose (Java 21 bytecode). A java package change
rolls the agent service automatically.

Windows note
------------

The legacy Windows branch (`tasks_java_win.yml` + `files/windows/java_dsc.ps1`)
is ported and FQCN-upgraded (`ansible.windows.win_dsc`/`win_shell`, cChoco
DSC resources) but is **untestable in the molecule matrix** — there is no
Windows test infra. Targets must already have cChoco bootstrapped (see the
sa-box-bootstrap-win role).

Usage with ansible galaxy workflow
----------------------------------

If you installed the `sa-jenkins-swarm-runner` role using the command


`
   ansible-galaxy install softasap.sa_jenkins_swarm_runner
`

the role will be available in the folder `library/softasap.sa_jenkins_swarm_runner`
Please adjust the path accordingly.

```YAML

     - {
         role: "softasap.sa_jenkins_swarm_runner"
       }

```

Testing (molecule)
------------------

- **default scenario (libvirt)** — full-join GOLD: a companion Jenkins
  master VM (`jenkins-master`, the local `sa-box-jenkins` sibling role with
  the `swarm` plugin installed through its own plugin flow) converges
  first; then agent VMs on ubuntu2404 / debian13 / rocky9 / alpine319 join
  it over the shared private network. Verify asserts, master-side, that
  each agent appears online with executors, and per agent: java floor
  (17+), the pinned jar version (read from the jar's maven metadata),
  service enabled + running (systemd / OpenRC), and a restart-safe rejoin.
- **docker scenario** — master-less: geerlingguy ubuntu2404/ubuntu2604
  containers with the safe cgroup-v2 recipe. With no master to join, the
  service is rendered + enabled but not started (docker_test convention);
  verify proves java at the floor, the jar actually executes
  (`--help`), the pinned version, and the root-only rendered unit.

```
poetry run molecule test -s default   # libvirt, full join (KVM required)
poetry run molecule test -s docker    # CI-friendly, master-less
```

Upgrades and drops vs the legacy role
-------------------------------------

- `agent_version` 3.15 (2018) → current release line (verified live on
  repo.jenkins-ci.org); downloads now verify the published `.sha256`
  sidecar.
- Legacy oracle-java leftovers dropped: the dead `templates/java/get_java.py.j2`
  download helper (referenced by no task) and its defaults
  (`known_hashes`, `alternative_java_6_7_mirror`,
  `java_debian_install_method`, `java_download_folder`, `java_alias`,
  `option_validate_checksum`, `option_accept_non_oracle_mirror`).
- `.travis.yml` and the `tests/Dockerfile.*` travis harness replaced by
  GitHub Actions CI + the molecule docker scenario.
- Service restarts moved to handlers (the legacy unconditional
  `daemon-reload` + `restart` broke idempotence); `JAVA_OPTS` is now
  actually consumed by the systemd unit; the secret-bearing unit/init
  scripts are `0600` and templated with `no_log`.
- The duplicate legacy "create directory" pair was merged into one task.
- The client JVM's tmpdir is pinned to `{{ agent_install_dir }}/tmp`
  (disk-backed): Jenkins's TemporarySpaceMonitor (1 GiB threshold) marks
  agents offline when `java.io.tmpdir` sits on a small `/tmp` tmpfs — the
  debian trixie default and the generic/alpine319 box both ship one
  (observed live: "Disk space is below threshold of 1.00 GiB. Only 990 MiB
  out of 990 MiB left on /tmp").
- The galaxy usage example above also fixes the legacy README's
  copy-paste (`softasap.sa-nginx` → this role's galaxy name).

## Migration notes

### From 1.1.0

If you migrate from 1.1.0, grep your playbooks for the variables below — setting any of them now has no effect.

- `option_validate_checksum`, `option_accept_non_oracle_mirror` — removed. Never read by any task, so setting them had no effect; the swarm client download now always verifies the published sha256 sidecar.

Copyright and license
---------------------

Code is dual licensed under the [BSD 3 clause] (https://opensource.org/licenses/BSD-3-Clause) and the [MIT License] (http://opensource.org/licenses/MIT). Choose the one that suits you best.

Reach us:

Subscribe for roles updates at [FB] (https://www.facebook.com/SoftAsap/)

Join gitter discussion channel at [Gitter](https://gitter.im/softasap)

Discover other roles at  http://www.softasap.com/roles/registry_generated.html

visit our blog at http://www.softasap.com/blog/archive.html
