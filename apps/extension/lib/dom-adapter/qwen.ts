import { BaseDomAdapter } from "./base";
import { QwenProvider } from "../providers/qwen";
import { ProviderId } from "../providers/types";

export class QwenDomAdapter extends BaseDomAdapter {
  constructor() {
    super(QwenProvider);
  }

  getProviderId(): ProviderId {
    return 'qwen';
  }

  // Qwen specific overrides could go here — currently base is enough
  // Keep method to show extension point
}
