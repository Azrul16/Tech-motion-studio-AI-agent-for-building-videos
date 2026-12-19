/* TechMotion Studio V2 - Renderer Root Composition */
import { Composition, registerRoot } from "remotion";
import React from "react";
import { TestComp } from "./compositions/TestComp";
import { GoldenDemo } from "./compositions/GoldenDemo";

registerRoot(
  <Composition
    id="test"
    component={TestComp}
    durationInFrames={90}
    fps={30}
    width={2560}
    height={1440}
  />
);

registerRoot(
  <Composition
    id="golden-demo"
    component={GoldenDemo}
    durationInFrames={900}
    fps={30}
    width={2560}
    height={1440}
  />
);

// Portrait versions
registerRoot(
  <Composition
    id="test-portrait"
    component={TestComp}
    durationInFrames={90}
    fps={30}
    width={1440}
    height={2560}
  />
);

registerRoot(
  <Composition
    id="golden-demo-portrait"
    component={GoldenDemo}
    durationInFrames={900}
    fps={30}
    width={1440}
    height={2560}
  />
);