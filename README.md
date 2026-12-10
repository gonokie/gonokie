<p align="center">
  <img src="assets/banner.svg" alt="Punith Prabhakar Reddy, Applied Cryptography, Zero-Knowledge Systems and Distributed Infrastructure" width="100%" />
</p>

<p align="center">
  <a href="https://gonokie.dev"><img src="https://img.shields.io/badge/web-gonokie.dev-0f172a?style=flat-square&logo=safari&logoColor=38bdf8" alt="Website" /></a>
  <a href="https://www.linkedin.com/in/gonokie"><img src="https://img.shields.io/badge/linkedin-gonokie-0f172a?style=flat-square&logo=linkedin&logoColor=38bdf8" alt="LinkedIn" /></a>
  <a href="mailto:punith.p@icloud.com"><img src="https://img.shields.io/badge/email-punith.p%40icloud.com-0f172a?style=flat-square&logo=maildotru&logoColor=2dd4bf" alt="Email" /></a>
</p>

---

### Research & Engineering Focus

I build and empirically evaluate **privacy-enhancing cryptographic systems** for institutional distributed ledgers, focusing on the gap between formal cryptographic guarantees and real-world network, timing, and constraint-soundness leakage.

- **Zero-Knowledge Compliance Circuits** designing constant-shape R1CS (`arkworks`, `gnark`) and PLONKish lookup (`halo2`) circuits with Sorted Indexed Merkle Tree non-membership and threshold audit custody.
- **Empirical Leakage & Side-Channel Evaluation** quantifying metadata, traffic-analysis, and interleaved TVLA timing side channels against shielded settlement protocols and designing constant-rate batch defences.
- **Distributed Systems & Verification** profiling multi-node BFT verification clusters, automated differential constraint fuzzing, hidden-order RSA VDF / Proof of Exponentiation benchmarks, and production Kubernetes / cloud security infrastructure.

---

### Featured Research Prototypes

| Repository | Stack | Scope & Empirical Highlights | CI |
| :--- | :--- | :--- | :---: |
| **[zk-leakage-lab](https://github.com/gonokie/zk-leakage-lab)** | `Rust` · `arkworks` · `halo2` · `Python` | 7-crate workspace comparing BN254 Groth16 (`10,029 R1CS`, `61.7 ms` prove, `128 B`) vs transparent Halo2 IPA 8-bit lookups (`zero trusted setup`), 3-class R1CS forgery exploits, interleaved TVLA Welch t-test timing harness (`\|t\|: 448.6 -> 0.65`), Pietrzak vs Wesolowski RSA PoE, and 3-party oblivious liquidity netting (`61.7%` liquidity saved, hub AUROC `1.000 -> 0.500`). | [![CI](https://github.com/gonokie/zk-leakage-lab/actions/workflows/ci.yml/badge.svg)](https://github.com/gonokie/zk-leakage-lab/actions/workflows/ci.yml) |
| **[dlps-zkp-bench](https://github.com/gonokie/dlps-zkp-bench)** | `Go` · `gnark` · `Python` | 4-node and 7-node BFT validator cluster with concurrent BN254 Groth16/PLONK verification, 6-stage ZKP-extended DLPS bottleneck profiler, live passive packet-sniffer attacks (originator gossip deanonymisation `100% -> 30%`, wire std `141.6 B -> 0.8 B`), and 6-class automated Groth16 differential constraint auditor. | [![CI](https://github.com/gonokie/dlps-zkp-bench/actions/workflows/ci.yml/badge.svg)](https://github.com/gonokie/dlps-zkp-bench/actions/workflows/ci.yml) |
| **[zk-selective-compliance](https://github.com/gonokie/zk-selective-compliance)** | `Go` · `gnark` · `Solidity` · `Python` | Six-predicate constant-shape BN254 compliance circuit (whitelist Merkle tree up to 65,536 institutions, Sorted Indexed Merkle Tree sanctions non-membership, in-circuit BabyJubjub ElGamal + MiMC encryption), 3-of-5 Shamir threshold custody, exported EVM Solidity verifiers, and ISO 20022 leakage mitigation (`hub AUROC 0.734 -> 0.504`, `MI 0.000 bits`). | [![CI](https://github.com/gonokie/zk-selective-compliance/actions/workflows/ci.yml/badge.svg)](https://github.com/gonokie/zk-selective-compliance/actions/workflows/ci.yml) |

---

### Systems & Cryptographic Tooling

```text
Cryptography & PETs   arkworks (BN254 Groth16) · halo2 (Pasta IPA, lookups) · gnark (Groth16/PLONK)
                      Shamir Threshold Custody · Additive SMPC / Beaver Triples · RSA VDF / PoE · TVLA
Languages             Rust · Go · Python · SQL · TypeScript · Bash · Solidity
Infrastructure        Linux · Kubernetes (AKS) · Docker · Terraform · Ansible · Azure · GCP · AWS · Prometheus
Data & Evaluation     NumPy · scikit-learn · Matplotlib · BigQuery · PostgreSQL · Statistical Modelling
```

---

### Background

- **Research Engineer & Teaching Assistant, Dublin City University (2026 to present)** building BigQuery peak-detection pipelines, NLP classification workflows, and a vault-backed secure egress API gateway while teaching postgraduate Python and SQL practicals.
- **DevOps & Automation Specialist, Ralph Lauren Corporation (2022 to 2025)** operated RLGPT on Azure Kubernetes Service for 9,000+ internal users, built reusable Terraform/Ansible modules (~72% faster provisioning), and automated enterprise IAM audit controls (~90% overhead reduction).
- **Education** MSc in Business Analytics (Dublin City University, 2.1) and First Class BSc in Computer Science, Mathematics & Electronics (Christ University, Bangalore).
