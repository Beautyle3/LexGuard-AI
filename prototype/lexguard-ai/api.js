/* API stub: 只返回 mock，不连接真实后端或模型。
 *
 * 约定（后续接真实接口时保持同样的形状）：
 * POST /api/review
 * request:  { file_name: string, party: "seller" | "buyer" }
 * response: { code: 0, data: { contract, mechanics, risks, unchecked } }
 *
 * GET /api/contract/:id
 * response: { code: 0, data: { contract, mechanics, risks, unchecked } }
 */
window.API = (() => {
  const delay = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

  async function reviewContract({ fileName, party = "seller" } = {}) {
    await delay(950); // 模拟解析和模型调用等待，展示 loading 状态

    // TODO: replace with fetch("/api/review", { method: "POST", body: ... })
    const risks = window.DB.risks[party] || window.DB.risks.seller;
    return {
      code: 0,
      data: {
        contract: { ...window.DB.contract, name: fileName || window.DB.contract.name },
        party,
        mechanics: window.DB.mechanics,
        risks,
        unchecked: window.DB.unchecked,
      },
    };
  }

  async function getContract(id) {
    await delay(300);
    // TODO: replace with fetch(`/api/contract/${id}`)
    return {
      code: 0,
      data: {
        contract: window.DB.contract,
        mechanics: window.DB.mechanics,
        risks: window.DB.risks,
        unchecked: window.DB.unchecked,
        clean: window.DB.clean,
        id,
      },
    };
  }

  return { reviewContract, getContract };
})();
