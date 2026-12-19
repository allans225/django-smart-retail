export const ShippingAPI = {
    async updateFreightandDeadline(variationId, quantity, url) {
        return await postJsonData(url, {
            variation_id: variationId,
            quantity: Number(quantity) || 1,
        });
    }
}

function getCsrfToken() {
    const inputToken = document.querySelector('[name=csrfmiddlewaretoken]')?.value;
    if (inputToken) return inputToken;

    const match = document.cookie.match(/(?:^|;\s*)csrftoken=([^;]+)/);
    return match ? decodeURIComponent(match[1]) : '';
}

async function postJsonData(url, payload) {
    const response = await fetch(url, {
        method: 'POST',
        body: JSON.stringify(payload),
        headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': getCsrfToken(),
            'X-Requested-With': 'XMLHttpRequest',
        },
    })

    const data = await response.json().catch(() => ({}));

    if (!response.ok) {
        throw {
            status: response.status,
            message: data.error || data.message || 'Falha na comunicação com o servidor',
        };
    }

    return data;
}