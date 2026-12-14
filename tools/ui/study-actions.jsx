import { Button } from "@astryxdesign/core/Button";
import "@astryxdesign/core/astryx.css";
import React from "react";
import { flushSync } from "react-dom";
import { createRoot } from "react-dom/client";

window.arfStudyActions = (container, actions) => {
  const root = createRoot(container);
  flushSync(() => root.render(
    actions.map(({ id, label, primary, open }) =>
      <Button key={id} id={id} variant={primary ? "primary" : "secondary"} onClick={open}>
        {label}
      </Button>
    )
  ));
  return () => root.unmount();
};
