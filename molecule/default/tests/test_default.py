import os

import testinfra.utils.ansible_runner

testinfra_hosts = testinfra.utils.ansible_runner.AnsibleRunner(
    os.environ['MOLECULE_INVENTORY_FILE']).get_hosts('all')


def test_hosts_file(host):
    f = host.file('/etc/hosts')

    assert f.exists
    assert f.user == 'root'
    assert f.group == 'root'


def test_java_installed(host):
    java = host.file('/usr/bin/java')

    assert java.exists


def test_swarm_jar_installed(host):
    jar = host.file('/opt/jenkins/swarm-client-1258.vda_14ddda_0613.jar')

    assert jar.exists
    assert jar.user == 'root'
