#!/usr/bin/env node
import 'source-map-support/register';
import * as cdk from 'aws-cdk-lib';
import { MedTrackStack } from '../lib/medtrack-stack';

const app = new cdk.App();
new MedTrackStack(app, 'MedTrackStack', {});
