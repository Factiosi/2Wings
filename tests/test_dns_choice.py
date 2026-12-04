from __future__ import annotations

import unittest

from src.modules.dns.service import ALL_ADAPTERS_KEY, DnsAdapterInfo, DnsPageState
from src.ui.pages.dns import AUTO_DNS_KEY, CUSTOM_DNS_KEY, current_choice

PROVIDERS = {"Comss::Comss": (["83.220.169.155", "212.109.195.93"], [])}


def state(*infos: DnsAdapterInfo, selected: str = ALL_ADAPTERS_KEY) -> DnsPageState:
    return DnsPageState(
        adapters=[ALL_ADAPTERS_KEY, *(info.name for info in infos)],
        adapter_labels={},
        selected_adapter=selected,
        adapter_info=infos[0] if infos and selected != ALL_ADAPTERS_KEY else None,
        all_adapters_info=list(infos),
        ipv6_available=False,
    )


class CurrentDnsChoiceTests(unittest.TestCase):
    def test_provider_from_the_list_is_shown(self) -> None:
        info = DnsAdapterInfo("Ethernet", ["83.220.169.155", "212.109.195.93"], [], False)
        self.assertEqual(current_choice(state(info), PROVIDERS), ("Comss::Comss", []))

    def test_dhcp_is_auto(self) -> None:
        info = DnsAdapterInfo("Ethernet", [], [], True)
        self.assertEqual(current_choice(state(info, selected="Ethernet"), PROVIDERS), (AUTO_DNS_KEY, []))

    def test_unknown_addresses_go_to_own_settings(self) -> None:
        info = DnsAdapterInfo("Ethernet", ["9.9.9.10"], [], False)
        self.assertEqual(current_choice(state(info), PROVIDERS), (CUSTOM_DNS_KEY, ["9.9.9.10"]))


if __name__ == "__main__":
    unittest.main()
