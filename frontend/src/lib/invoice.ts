/** Wallet link for a pending BOLT11, using the package `payLink`. */

import { payLink, type Invoice } from "@tollbooth-dpyc/web";

export function invoicePayLink(requestId: string, bolt11: string, sats: number): string | null {
  const invoice: Invoice = {
    id: requestId,
    checkoutLink: null,
    bolt11,
    sats,
  };
  return payLink(invoice);
}
